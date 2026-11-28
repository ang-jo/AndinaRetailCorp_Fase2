"""Comprueba el DW, las salidas MDX, el motor DAX y la asignación K-means."""

import csv
import json
import math
import os
from pathlib import Path

import pyodbc


ROOT = Path(__file__).resolve().parents[1]
CHECKS = Path(__file__).resolve().parent
REPORTS = ROOT / "07_reportes"
BASE = json.loads((REPORTS / "conciliacion_excel_2024.json").read_text(encoding="utf-8"))
INVARIANTS = {
    "DimTiempo": 366, "DimCliente": 120, "DimProducto": 20, "DimCanal": 2, "DimVendedor": 5,
    "DimRegion": 4, "FactVentas": 850, "FactFinanzasMensual": 12, "FactActividadWeb": 120,
}


def verify_number(label, expected, actual, tolerance=0.000001):
    if expected is None or actual is None:
        if expected is not None or actual is not None:
            raise AssertionError(f"{label}: {actual!r} ≠ {expected!r}")
        return
    if not math.isclose(float(actual), float(expected), abs_tol=tolerance, rel_tol=0):
        raise AssertionError(f"{label}: {actual!r} ≠ {expected!r}")


def csv_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def sql_validate(cur):
    verified = {}
    for table, expected in INVARIANTS.items():
        condition = " WHERE EsActual=1" if table == "DimCliente" else ""
        count = cur.execute(f"SELECT COUNT(*) FROM dbo.{table}{condition}").fetchval()
        verify_number(table, expected, count)
        verified[table] = count
    fks = cur.execute("""
        SELECT TOP (100) OBJECT_NAME(fkc.parent_object_id), COL_NAME(fkc.parent_object_id, fkc.parent_column_id),
           OBJECT_NAME(fkc.referenced_object_id), COL_NAME(fkc.referenced_object_id, fkc.referenced_column_id),
           fk.is_disabled, fk.is_not_trusted
        FROM sys.foreign_key_columns fkc JOIN sys.foreign_keys fk ON fk.object_id=fkc.constraint_object_id
        WHERE OBJECT_NAME(fkc.parent_object_id) LIKE 'Fact%'
           OR OBJECT_NAME(fkc.parent_object_id)='DimCliente'
        ORDER BY fk.name
    """).fetchall()
    verify_number("FK declaradas", 11, len(fks))
    for child, fk, parent, pk, inactive, untrusted in fks:
        if inactive or untrusted:
            raise AssertionError(f"FK inactiva o no confiable: {child}.{fk}")
        count = cur.execute(
            f"SELECT COUNT(*) FROM dbo.[{child}] c LEFT JOIN dbo.[{parent}] d "
            f"ON c.[{fk}]=d.[{pk}] WHERE c.[{fk}] IS NOT NULL AND d.[{pk}] IS NULL"
        ).fetchval()
        verify_number(f"FK huérfana {child}.{fk}", 0, count)

    row = cur.execute("""
        WITH Fi AS (
            SELECT SUM(Ingresos) ingresos, SUM(UtilidadNeta) utilidad, SUM(CostoVentas) costo,
              SUM(GastosOperativos) gastos, SUM(InversionesRealizadas) inversion, SUM(FlujoCaja) flujo
            FROM dbo.FactFinanzasMensual
        ), Ve AS (
            SELECT SUM(v.Total) ventas, COUNT(DISTINCT v.OrdenID) ordenes, COUNT(DISTINCT c.ClienteID) clientes
            FROM dbo.FactVentas v JOIN dbo.DimCliente c ON c.ClienteKey=v.ClienteKey
        ), We AS (
            SELECT SUM(VisitasWeb) visitas, SUM(ConversionesWeb) conversiones FROM dbo.FactActividadWeb
        )
        SELECT ingresos, utilidad, costo, gastos, inversion, flujo, ventas, ordenes, clientes, visitas, conversiones,
           (ingresos-costo)/NULLIF(CAST(ingresos AS decimal(18,2)),0) margen_bruto,
           utilidad/NULLIF(CAST(ingresos AS decimal(18,2)),0) margen_neto,
           utilidad/NULLIF(CAST(inversion AS decimal(18,2)),0) roi,
           gastos/NULLIF(CAST(ingresos AS decimal(18,2)),0) indice_gastos,
           CONVERT(decimal(18,6),conversiones)/NULLIF(visitas,0) conversion,
           ventas/NULLIF(clientes,0) ventas_por_cliente, ventas/NULLIF(ordenes,0) ticket
        FROM Fi CROSS JOIN Ve CROSS JOIN We
    """).fetchone()
    annual = BASE["indicadores"]
    for name, value in zip((item[0] for item in cur.description), row, strict=True):
        verify_number(name, annual[name], value)

    months = cur.execute("""
        WITH Sales AS (
            SELECT TiempoKey / 100 MesKey, SUM(Total) Ventas,
                COUNT(DISTINCT OrdenID) Ordenes
            FROM dbo.FactVentas GROUP BY TiempoKey / 100
        )
        SELECT f.Ingresos, f.UtilidadNeta, s.Ventas, s.Ordenes,
            (f.Ingresos-p.Ingresos)/NULLIF(CAST(p.Ingresos AS decimal(18,2)),0),
            (s.Ventas-ps.Ventas)/NULLIF(CAST(ps.Ventas AS decimal(18,2)),0)
        FROM dbo.FactFinanzasMensual f
        LEFT JOIN dbo.FactFinanzasMensual p ON p.TiempoKey=f.TiempoKey-100
        LEFT JOIN Sales s ON s.MesKey=f.TiempoKey/100
        LEFT JOIN Sales ps ON ps.MesKey=s.MesKey-1
        ORDER BY f.TiempoKey
    """).fetchall()
    verify_number("Períodos", len(BASE["mensual"]), len(months))
    for baseline, record in zip(BASE["mensual"], months, strict=True):
        keys = ("ingresos", "utilidad", "ventas", "ordenes", "crecimiento_ingresos", "crecimiento_ventas")
        for key, item in zip(keys, record, strict=True):
            verify_number(f"{baseline['mes']} / {key}", baseline[key], item)
    for channel, total in cur.execute("SELECT Canal, SUM(Total) FROM dbo.vw_VentasDetalle GROUP BY Canal").fetchall():
        verify_number(f"Canal {channel}", BASE["canal"][channel], total)
    cross = cur.execute("SELECT Segmento, Categoria, SUM(Total) FROM dbo.vw_VentasDetalle GROUP BY Segmento,Categoria").fetchall()
    verify_number("Cruces con ventas", len(BASE["segmento_categoria"]), len(cross))
    for segment, category, total in cross:
        key = f"{segment} / {category}"
        verify_number(key, BASE["segmento_categoria"][key], total)
    alerts = cur.execute("SELECT COUNT(*) FROM dbo.FactVentas WHERE FlagCalidad=1").fetchval()
    recent = cur.execute("""
        SELECT TOP(3) CargaID, Estado, Cargados, Rechazados
        FROM dbo.etl_Bitacora
        WHERE Estado IN ('OK','OK_CON_ALERTAS')
        ORDER BY CargaID DESC
    """).fetchall()
    if len(recent) < 2 or any(row[2] != 982 or row[3] != 0 for row in recent[:2]):
        raise AssertionError("Se requieren dos cargas correctas con 982 filas dimensionales de hechos.")
    return {
        "conteos": verified, "fk_activas_y_sin_huerfanas": len(fks),
        "kpis_conciliados": 12, "meses_comparados": len(months), "cruces": len(cross),
        "ventas_con_alerta": alerts, "recargas_revisadas": [row[0] for row in recent],
    }


def validate_mdx():
    output = REPORTS / "olap_mdx"
    year = csv_rows(output / "01_resumen_ejecutivo.csv")[0]
    annual = BASE["indicadores"]
    for measure, key in {
        "Ventas": "ventas", "Ordenes": "ordenes", "Clientes compradores": "clientes",
        "Ingresos": "ingresos", "Utilidad neta": "utilidad", "Margen bruto": "margen_bruto",
        "Margen neto": "margen_neto", "ROI": "roi", "Flujo de caja": "flujo",
        "Indice de gastos": "indice_gastos", "Visitas web": "visitas", "Conversiones web": "conversiones",
        "Conversion web": "conversion", "Ventas por cliente": "ventas_por_cliente",
        "Ticket promedio": "ticket",
    }.items():
        verify_number(f"MDX {measure}", annual[key], year[measure])
    grain = csv_rows(output / "09_validar_granularidad.csv")
    if grain[1]["Visitas web"] or grain[2]["Visitas web"] or grain[2]["Ingresos"]:
        raise AssertionError("El cubo replica medidas por debajo de su grano.")
    return {"consultas_mdx": len(list(output.glob("*.csv"))), "granos": "Ventas día / Finanzas mes / Web año"}


def validate_other():
    a = csv_rows(ROOT / "06_mineria_datos/resultados/asignacion_clientes.csv")
    ids = {row.get("ClienteID") or row.get("cliente_id") for row in a}
    if len(a) != len(ids) or ids != set(BASE["cliente"]):
        raise AssertionError("Asignaciones K-means sin correspondencia única con compradores.")
    power = json.loads((CHECKS / "validacion_powerbi.json").read_text(encoding="utf-8-sig"))["PowerBI"]
    annual = BASE["indicadores"]
    verify_number("DAX ventas", annual["ventas"], power["[Ventas]"])
    verify_number("DAX ingresos", annual["ingresos"], power["[Ingresos]"])
    verify_number("DAX e-commerce", BASE["canal"]["E-commerce"], power["[VentasEcommerce]"])
    verify_number("DAX control finanzas por canal", annual["ingresos"], power["[FinanzasAlFiltrarCanal]"])
    verify_number("DAX control web por mes", annual["visitas"], power["[VisitasConFiltroEnero]"])
    verify_number("DAX crecimiento de enero", None, power["[CrecimientoVentasEnero]"])
    verify_number("DAX ingresos de enero", None, power["[CrecimientoIngresosEnero]"])
    return {"asignaciones_cluster": len(a), "power_bi": "Ventas, ingresos, e-commerce, filtros y enero conciliados"}


def main():
    server = os.getenv("ANDINA_SQL_SERVER", r".\SQLEXPRESS")
    config = os.getenv("ANDINA_ODBC_CONNECTION") or (
        "DRIVER={ODBC Driver 18 for SQL Server};"
        f"SERVER={server};DATABASE=DW_AndinaRetailCorp;Trusted_Connection=yes;TrustServerCertificate=yes"
    )
    with pyodbc.connect(config) as connection:
        sql = sql_validate(connection.cursor())
    report = {"estado": "APROBADO", "sql": sql, "ssas": validate_mdx(), "segmentacion_y_bi": validate_other()}
    output = CHECKS / "resultado_conciliacion.json"
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("ANDINA RETAIL | CONCILIACIÓN INTEGRADA 2024")
    print(f"SQL Server: {server} | 6 dimensiones y 3 hechos | {sql['fk_activas_y_sin_huerfanas']} FK sin huérfanos")
    print(f"SQL Server: {sql['kpis_conciliados']} KPIs y {sql['meses_comparados']} meses conciliados con el Excel")
    print(f"Recargas observadas: {sql['recargas_revisadas']} | 982 filas de hechos por recarga")
    print(f"SSAS: {report['ssas']['consultas_mdx']} consultas | {report['ssas']['granos']}")
    print("Power BI: filtros de canal y mes comprobados | enero sin período anterior")
    print(f"K-means: {report['segmentacion_y_bi']['asignaciones_cluster']} asignaciones únicas")
    print(f"Resultado: {report['estado']} | 11_pruebas/{output.name}")


if __name__ == "__main__":
    main()
