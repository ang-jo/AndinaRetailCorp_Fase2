"""Extrae las hojas del Excel y ejecuta el contrato de carga en SQL Server."""

import argparse
from contextlib import closing
from datetime import date, datetime
from hashlib import file_digest
import json
import os
from pathlib import Path
from time import perf_counter

import pyodbc

from validaciones import HOJAS, extraer, perfil_destino, perfil_fuente


RAIZ = Path(__file__).resolve().parents[1]
ARCHIVO = RAIZ / "01_fuentes" / "datos_andina_retail_corp (2).xlsx"
LOGS = Path(__file__).resolve().parent / "logs"
DESTINOS = {"Clientes": "stg_Clientes", "Ventas": "stg_Ventas", "Finanzas_Mensual": "stg_Finanzas"}


def conectar(*, autocommit=False):
    cadena = os.environ.get("ANDINA_ODBC_CONNECTION")
    if not cadena:
        servidor = os.environ.get("ANDINA_SQL_SERVER", r".\SQLEXPRESS")
        cadena = ("DRIVER={ODBC Driver 18 for SQL Server};"
                  f"SERVER={servidor};DATABASE=DW_AndinaRetailCorp;Trusted_Connection=yes;"
                  "Encrypt=yes;TrustServerCertificate=yes;")
    return pyodbc.connect(cadena, autocommit=autocommit, timeout=15)


def serializar(valor):
    if valor is None:
        return None
    if isinstance(valor, datetime):
        return valor.date().isoformat()
    if isinstance(valor, date):
        return valor.isoformat()
    return str(valor)


def guardar_json(ruta, datos):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2, default=str, allow_nan=False) + "\n", encoding="utf-8")


def cargar(hojas, perfil):
    origen = "Python/Excel"
    with closing(conectar()) as conexion:
        cursor = conexion.cursor()
        try:
            cursor.execute("IF @@TRANCOUNT = 0 BEGIN TRANSACTION;")
            cursor.execute("EXEC dbo.usp_PrepararCarga @Origen=?", origen)
            for hoja, tabla in DESTINOS.items():
                nombres = ",".join(f"[{col}]" for col in ("FilaOrigen", *HOJAS[hoja]))
                marcadores = ",".join("?" for _ in range(len(HOJAS[hoja]) + 1))
                filas = [(n, *(serializar(v) for v in valores)) for n, *valores in hojas[hoja]]
                if filas:
                    cursor.executemany(f"INSERT INTO dbo.[{tabla}] ({nombres}) VALUES ({marcadores})", filas)
            cursor.execute("EXEC dbo.usp_CargarAndina @Origen=?", origen)
            while not cursor.description:
                if not cursor.nextset():
                    raise ValueError("El procedimiento de carga omitió su resumen de ejecución")
            nombres_resumen = [col[0] for col in cursor.description]
            resumen = dict(zip(nombres_resumen, cursor.fetchone(), strict=True))
            posterior = perfil_destino(cursor, perfil)
            conexion.commit()
            return resumen, posterior
        except Exception as error:
            conexion.rollback()
            try:
                cursor.execute("EXEC dbo.usp_RegistrarFallo @Origen=?, @Mensaje=?", origen, str(error)[:2000])
                conexion.commit()
            except pyodbc.Error:
                conexion.rollback()
            raise


def main():
    argumentos = argparse.ArgumentParser(description=__doc__)
    argumentos.add_argument("--excel", type=Path, default=ARCHIVO, help="Ruta del libro de origen")
    argumentos.add_argument("--solo-perfil", action="store_true", help="Explora el Excel sin conectar al DW")
    args = argumentos.parse_args()
    inicio = datetime.now().astimezone()
    tic = perf_counter()
    registro = {"inicio": inicio.isoformat(timespec="seconds"), "archivo": args.excel.name,
                "modo": "perfil" if args.solo_perfil else "carga_sql"}
    try:
        with args.excel.open("rb") as archivo:
            registro["sha256"] = file_digest(archivo, "sha256").hexdigest()
        hojas = extraer(args.excel)
        registro["filas_extraidas_por_hoja"] = {hoja: len(filas) for hoja, filas in hojas.items()}
        perfil = perfil_fuente(hojas)
        perfil["origen"] = {"archivo": registro["archivo"], "sha256": registro["sha256"]}
        guardar_json(LOGS / "calidad_antes_etl.json", perfil)
        print("Extracción del Excel", registro["filas_extraidas_por_hoja"])
        print("Comprobaciones de negocio", perfil["comprobaciones_filas_que_fallan"])
        if not args.solo_perfil:
            resumen, posterior = cargar(hojas, perfil)
            registro["sql_resumen"] = resumen
            posterior["carga"] = resumen
            guardar_json(LOGS / "calidad_despues_etl.json", posterior)
            print("Resumen SQL Server", resumen)
            print("Conciliación de ventas e ingresos", posterior["diferencia_ventas_vs_excel_usd"],
                  posterior["diferencia_ingresos_vs_excel_usd"])
        registro["estado"] = "finalizado"
    except Exception as error:
        registro["estado"] = "error"
        registro["mensaje"] = str(error)
        raise
    finally:
        registro["fin"] = datetime.now().astimezone().isoformat(timespec="seconds")
        registro["duracion_segundos"] = round(perf_counter() - tic, 3)
        marca = inicio.strftime("%Y%m%d_%H%M%S_%f")
        guardar_json(LOGS / f"{registro['modo']}_{marca}.json", registro)


if __name__ == "__main__":
    main()
