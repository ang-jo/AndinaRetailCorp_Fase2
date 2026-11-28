"""Perfilado reproducible de las fuentes y conciliación después de la carga."""

from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import load_workbook


HOJAS = {
    "Clientes": ("ClienteID", "Nombre", "Segmento", "Region", "FechaRegistro",
                 "VisitasWeb2024", "ConversionesWeb2024"),
    "Ventas": ("OrdenID", "Fecha", "ClienteID", "Categoria", "Producto", "Canal",
               "Cantidad", "PrecioUnitario", "Total", "Vendedor", "Region"),
    "Finanzas_Mensual": ("Mes", "Ingresos", "CostoVentas", "GastosOperativos", "UtilidadNeta",
                         "FlujoCaja", "InversionesRealizadas", "RetornoInversion"),
}
MESES = {nombre: mes for mes, nombre in enumerate((
    "enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
    "septiembre", "octubre", "noviembre", "diciembre"), 1)}
NUMERICAS = {"Clientes": HOJAS["Clientes"][-2:],
             "Ventas": ("Cantidad", "PrecioUnitario", "Total"),
             "Finanzas_Mensual": HOJAS["Finanzas_Mensual"][1:]}
MONEDA_TOLERANCIA = 0.02
ROI_TOLERANCIA = 0.00005


def extraer(ruta: Path) -> dict[str, list[tuple]]:
    libro = load_workbook(ruta, read_only=True, data_only=True)
    try:
        if "Contexto" not in libro.sheetnames:
            raise ValueError("El libro debe incluir la hoja descriptiva Contexto")
        hojas = {}
        for nombre, columnas in HOJAS.items():
            filas = libro[nombre].iter_rows(max_col=len(columnas), values_only=True)
            if next(filas, None) != columnas:
                raise ValueError(f"Encabezados inesperados en {nombre}")
            hojas[nombre] = [(numero, *fila) for numero, fila in enumerate(filas, 2)]
        return hojas
    finally:
        libro.close()


def perfil_base(nombre: str, datos: pd.DataFrame) -> dict:
    return {
        "filas_exploradas": len(datos),
        "duplicados_fila_completa_exceso": int(datos.duplicated().sum()),
        "nulos_por_columna": {col: int(datos[col].isna().sum()) for col in datos},
        "tipos_observados_por_columna": {
            col: sorted({type(valor).__name__ for valor in datos[col].dropna()}) for col in datos
        },
        "estadisticas_numericas": {
            col: {clave: round(float(valor), 6) for clave, valor in
                  pd.to_numeric(datos[col], errors="coerce").describe().dropna().items()}
            for col in NUMERICAS[nombre]
        },
        "distribuciones_categoricas": {
            col: {str(valor): int(cantidad) for valor, cantidad in datos[col].value_counts().items()}
            for col in ("Canal", "Categoria", "Producto", "Region", "Segmento", "Vendedor", "Mes")
            if col in datos
        },
        "atipicos_regla_iqr": {col: resumen_iqr(datos[col]) for col in NUMERICAS[nombre]},
    }


def resumen_iqr(columna: pd.Series) -> dict:
    valores = pd.to_numeric(columna, errors="coerce").dropna()
    if valores.empty:
        return {"limite_inferior": None, "limite_superior": None, "registros": 0}
    q1, q3 = valores.quantile([0.25, 0.75])
    minimo, maximo = q1 - 1.5 * (q3 - q1), q3 + 1.5 * (q3 - q1)
    return {"limite_inferior": round(float(minimo), 6), "limite_superior": round(float(maximo), 6),
            "registros": int(((valores < minimo) | (valores > maximo)).sum())}


def fechas_iso(datos: pd.Series) -> pd.Series:
    return pd.to_datetime(datos, format="ISO8601", errors="coerce")


def perfil_fuente(hojas: dict[str, list[tuple]]) -> dict:
    tablas_crudas = {nombre: pd.DataFrame.from_records(hojas[nombre], columns=("FilaOrigen", *columnas))
                    for nombre, columnas in HOJAS.items()}
    tablas = {nombre: datos.drop(columns="FilaOrigen") for nombre, datos in tablas_crudas.items()}
    clientes, ventas, finanzas_crudas = [tablas[nombre] for nombre in HOJAS]
    notas = finanzas_crudas["Mes"].astype("string").str.strip().str.casefold().str.startswith("nota:", na=False)
    vacias = finanzas_crudas.isna().all(axis=1)
    finanzas = finanzas_crudas.loc[~(notas | vacias)].copy()
    clientes_id = clientes["ClienteID"].astype("string").str.strip()
    ventas_id = ventas["ClienteID"].astype("string").str.strip()
    clientes_region = clientes.drop_duplicates("ClienteID").set_index("ClienteID")["Region"]
    regiones_comparables = ventas_id.map(clientes_region).notna() & ventas["Region"].notna()
    mes = finanzas["Mes"].astype("string").str.strip().str.casefold().map(MESES)
    venta_fecha = fechas_iso(ventas["Fecha"])
    registro_fecha = fechas_iso(clientes["FechaRegistro"])
    ventas_num = ventas[list(NUMERICAS["Ventas"])].apply(pd.to_numeric, errors="coerce")
    clientes_num = clientes[list(NUMERICAS["Clientes"])].apply(pd.to_numeric, errors="coerce")
    finanzas_num = finanzas[list(NUMERICAS["Finanzas_Mensual"])].apply(pd.to_numeric, errors="coerce")
    retorno = finanzas_num["UtilidadNeta"] / finanzas_num["InversionesRealizadas"].replace(0, np.nan)
    comprobaciones = {
        "ordenid_duplicados_exceso": int(ventas["OrdenID"].duplicated().sum()),
        "clienteid_duplicados_exceso": int(clientes_id.duplicated().sum()),
        "mes_duplicados_exceso": int(mes.dropna().duplicated().sum()),
        "mes_no_reconocido": int(mes.isna().sum()),
        "ventas_fecha_invalida_o_fuera_2024": int((venta_fecha.dt.year != 2024).sum()),
        "clientes_fecha_registro_invalida_o_posterior_2024": int(
            (registro_fecha.isna() | (registro_fecha > pd.Timestamp("2024-12-31"))).sum()),
        "ventas_total_no_concilia": int((~np.isclose(
            ventas_num["Total"], ventas_num["Cantidad"] * ventas_num["PrecioUnitario"],
            rtol=0, atol=MONEDA_TOLERANCIA)).sum()),
        "ventas_cantidad_fuera_1_a_5_o_fraccionaria": int((~ventas_num["Cantidad"].isin(range(1, 6))).sum()),
        "ventas_precio_invalido": int((~ventas_num["PrecioUnitario"].gt(0)).sum()),
        "ventas_cliente_inexistente": int((ventas_id.isna() | ~ventas_id.isin(clientes_id.dropna())).sum()),
        "clientes_actividad_web_invalida": int((clientes_num.isna().any(axis=1)
            | clientes_num.lt(0).any(axis=1) | clientes_num.mod(1).ne(0).any(axis=1)
            | (clientes_num["ConversionesWeb2024"] > clientes_num["VisitasWeb2024"])).sum()),
        "finanzas_utilidad_no_concilia": int((~np.isclose(
            finanzas_num["UtilidadNeta"], finanzas_num["Ingresos"] - finanzas_num["CostoVentas"] - finanzas_num["GastosOperativos"],
            rtol=0, atol=MONEDA_TOLERANCIA)).sum()),
        "finanzas_roi_no_concilia": int((~np.isclose(finanzas_num["RetornoInversion"], retorno,
                                                      rtol=0, atol=ROI_TOLERANCIA)).sum()),
    }
    nombres = clientes.groupby("Nombre", dropna=True)["ClienteID"].nunique()
    alerta = (ventas["Vendedor"].eq("Equipo E-commerce") & ventas["Canal"].eq("Tienda física"))
    altas_por_id = pd.Series(registro_fecha.array, index=clientes_id).loc[~clientes_id.duplicated().to_numpy()]
    antes_del_alta = venta_fecha.lt(ventas_id.map(altas_por_id))
    diferencia_region = regiones_comparables & ventas["Region"].ne(ventas_id.map(clientes_region))
    monto, ingresos = ventas_num["Total"].sum(), finanzas_num["Ingresos"].sum()
    transacciones_mensual = ventas_num.assign(Mes=venta_fecha.dt.month).groupby("Mes")["Total"].sum()
    return {
        "hoja_contexto": "Referencia descriptiva. Excluida del staging.",
        "fuente_cruda": {nombre: perfil_base(nombre, datos) for nombre, datos in tablas.items()},
        "finanzas_filas_de_negocio": perfil_base("Finanzas_Mensual", finanzas),
        "exclusiones_esperadas": {
            "filas_financieras_vacias": [int(valor) for valor in tablas_crudas["Finanzas_Mensual"].loc[vacias, "FilaOrigen"]],
            "filas_financieras_nota": [int(valor) for valor in tablas_crudas["Finanzas_Mensual"].loc[notas, "FilaOrigen"]],
        },
        "comprobaciones_filas_que_fallan": comprobaciones,
        "diagnosticos_observados": {
            "ventas_region_distinta_de_residencia": int(diferencia_region.sum()),
            "ventas_equipo_ecommerce_en_tienda_fisica": int(alerta.sum()),
            "ventas_antes_de_fecha_registro": int(antes_del_alta.sum()),
            "ventas_con_ambos_motivos_de_alerta": int((alerta & antes_del_alta).sum()),
            "nombres_que_corresponden_a_varios_clienteid": int(nombres.gt(1).sum()),
            "clientes_con_nombre_compartido": int(nombres[nombres.gt(1)].sum()),
            "nombres_repetidos_exceso": int((nombres[nombres.gt(1)] - 1).sum()),
            "fecha_primera_venta": str(venta_fecha.min().date()),
            "fecha_ultima_venta": str(venta_fecha.max().date()),
            "fecha_registro_cliente_mas_antigua": str(registro_fecha.min().date()),
            "fecha_registro_cliente_mas_reciente": str(registro_fecha.max().date()),
            "clientes_sin_ventas_observadas": int((~clientes_id.isin(ventas_id)).sum()),
            "ventas_transaccionales_usd": round(float(monto), 2),
            "ingresos_contables_usd": round(float(ingresos), 2),
            "brecha_entre_fuentes_usd": round(float(ingresos - monto), 2),
            "proporcion_ventas_sobre_ingresos": round(float(monto / ingresos), 6) if ingresos else None,
            "delta_maximo_utilidad_usd": round(float((finanzas_num["UtilidadNeta"] - (finanzas_num["Ingresos"]
                - finanzas_num["CostoVentas"] - finanzas_num["GastosOperativos"])).abs().max()), 10),
            "delta_maximo_roi": round(float((finanzas_num["RetornoInversion"] - retorno).abs().max()), 10),
        },
        "comparacion_mensual_fuentes_usd": [{
            "mes_2024": int(mes.loc[fila]),
            "ventas_transaccionales": round(float(transacciones_mensual.get(mes.loc[fila], 0)), 2),
            "ingresos_contables": round(float(finanzas_num.loc[fila, "Ingresos"]), 2),
        } for fila in finanzas.index if pd.notna(mes.loc[fila]) and pd.notna(finanzas_num.loc[fila, "Ingresos"])],
        "tolerancias": {"moneda_usd": MONEDA_TOLERANCIA, "roi_fraccion": ROI_TOLERANCIA},
    }


def perfil_destino(cursor, perfil: dict) -> dict:
    esperados = {"DimTiempo": 366, "DimCliente": 120, "DimProducto": 20, "DimCanal": 2,
                 "DimVendedor": 5, "DimRegion": 4, "FactVentas": 850,
                 "FactFinanzasMensual": 12, "FactActividadWeb": 120}
    conteos = {}
    for tabla, esperado in esperados.items():
        filtro = " WHERE EsActual = 1" if tabla == "DimCliente" else ""
        filas = cursor.execute(f"SELECT COUNT(*) FROM dbo.[{tabla}]{filtro}").fetchval()
        conteos[tabla] = {"cargados": int(filas), "referencia_carga_inicial_fase_1": esperado,
                          "diferencia": int(filas) - esperado}
    relaciones = cursor.execute("""
        SELECT OBJECT_NAME(fk.parent_object_id), pc.name, OBJECT_NAME(fk.referenced_object_id), rc.name
        FROM sys.foreign_key_columns fkc
        JOIN sys.foreign_keys fk ON fk.object_id = fkc.constraint_object_id
        JOIN sys.columns pc ON pc.object_id = fkc.parent_object_id AND pc.column_id = fkc.parent_column_id
        JOIN sys.columns rc ON rc.object_id = fkc.referenced_object_id AND rc.column_id = fkc.referenced_column_id
        JOIN sys.tables pt ON pt.object_id = fk.parent_object_id
        WHERE SCHEMA_NAME(pt.schema_id) = 'dbo'
          AND OBJECT_NAME(fk.parent_object_id) LIKE 'Fact%';
    """).fetchall()
    huerfanos = {}
    for hija, llave, padre, pk in relaciones:
        total = cursor.execute(f"SELECT COUNT(*) FROM dbo.[{hija}] h LEFT JOIN dbo.[{padre}] p "
                               f"ON h.[{llave}] = p.[{pk}] WHERE h.[{llave}] IS NOT NULL AND p.[{pk}] IS NULL").fetchval()
        huerfanos[f"{hija}.{llave} → {padre}.{pk}"] = int(total)
    ventas, alertas = cursor.execute("SELECT SUM(Total), SUM(CONVERT(bigint, FlagCalidad)) FROM dbo.FactVentas").fetchone()
    ingresos = cursor.execute("SELECT SUM(Ingresos) FROM dbo.FactFinanzasMensual").fetchval()
    fuente = perfil["diagnosticos_observados"]
    return {"conteos": conteos, "llaves_foraneas_huerfanas": huerfanos,
            "diferencia_ventas_vs_excel_usd": round(float(ventas or 0) - fuente["ventas_transaccionales_usd"], 2),
            "diferencia_ingresos_vs_excel_usd": round(float(ingresos or 0) - fuente["ingresos_contables_usd"], 2),
            "ventas_marcadas_flag_calidad": int(alertas or 0),
            "versiones_cliente_historicas": int(cursor.execute(
                "SELECT COUNT(*) FROM dbo.DimCliente WHERE EsActual = 0").fetchval())}
