"""Conciliación independiente basada en las filas del Excel original."""

import csv
import hashlib
import json
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path

from openpyxl import load_workbook


ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "01_fuentes" / "datos_andina_retail_corp (2).xlsx"
REPORTS = ROOT / "07_reportes"


def amount(value):
    return Decimal(str(value)).quantize(Decimal("0.01"))


def ratio(numerator, denominator):
    return float(numerator / denominator) if denominator else None


def money_total(rows, column):
    return sum((amount(row[column]) for row in rows), Decimal(0))


def ranked(rows, key, total="Total"):
    groups = defaultdict(list)
    for row in rows:
        groups[row[key]].append(row)
    values = [(name, money_total(group, total)) for name, group in groups.items()]
    return dict(sorted(values, key=lambda pair: (-pair[1], str(pair[0]))))


def read_rows(sheet):
    columns, *rows = list(sheet.values)
    return [dict(zip(columns, row, strict=True)) for row in rows]


def run():
    book = load_workbook(INPUT, read_only=True, data_only=True)
    try:
        sales = read_rows(book["Ventas"])
        clients = read_rows(book["Clientes"])
        raw_finance = read_rows(book["Finanzas_Mensual"])
    finally:
        book.close()
    finances = [row for row in raw_finance if isinstance(row["Ingresos"], (float, int))]
    clients_by_id = {row["ClienteID"]: row for row in clients}
    for row in sales:
        row["Fecha"] = date.fromisoformat(str(row["Fecha"])[:10])
        row["Segmento"] = clients_by_id[row["ClienteID"]]["Segmento"]
        row["Segmento y categoría"] = f'{row["Segmento"]} / {row["Categoria"]}'
    date_range = [min(x["Fecha"] for x in sales), max(x["Fecha"] for x in sales)]
    sales_total = money_total(sales, "Total")
    income = money_total(finances, "Ingresos")
    profit = money_total(finances, "UtilidadNeta")
    cost = money_total(finances, "CostoVentas")
    expenses = money_total(finances, "GastosOperativos")
    investment = money_total(finances, "InversionesRealizadas")
    cash = money_total(finances, "FlujoCaja")
    visits = sum(x["VisitasWeb2024"] for x in clients)
    conversions = sum(x["ConversionesWeb2024"] for x in clients)
    active = len({x["ClienteID"] for x in sales})
    orders = len({x["OrdenID"] for x in sales})
    previous_sales = previous_income = 0
    monthly = []
    for month, finance in enumerate(finances, start=1):
        period = [row for row in sales if row["Fecha"].month == month]
        month_sales = money_total(period, "Total")
        month_income = amount(finance["Ingresos"])
        month_profit = amount(finance["UtilidadNeta"])
        month_investment = amount(finance["InversionesRealizadas"])
        previous_category = ranked(
            [row for row in sales if row["Fecha"].month == month - 1], "Segmento y categoría"
        )
        segment_category = ranked(period, "Segmento y categoría")
        monthly.append(
            {
                "mes": finance["Mes"],
                "ingresos": month_income,
                "costos": amount(finance["CostoVentas"]),
                "gastos": amount(finance["GastosOperativos"]),
                "utilidad": month_profit,
                "flujo": amount(finance["FlujoCaja"]),
                "margen_bruto": ratio(month_income - amount(finance["CostoVentas"]), month_income),
                "margen_neto": ratio(month_profit, month_income),
                "roi": ratio(month_profit, month_investment),
                "crecimiento_ingresos": ratio(month_income - previous_income, previous_income),
                "ventas": month_sales,
                "ordenes": len(period),
                "crecimiento_ventas": ratio(month_sales - previous_sales, previous_sales),
                "crecimiento_segmento_categoria": {
                    name: ratio(value - previous_category.get(name, 0), previous_category.get(name, 0))
                    for name, value in segment_category.items()
                },
            }
        )
        previous_sales, previous_income = month_sales, month_income

    repeats = Counter(x["Nombre"] for x in clients)
    integrity = {
        "ordenes_duplicadas": len(sales) - orders,
        "clientes_duplicados_por_id": len(clients) - len(clients_by_id),
        "nulos_ventas": sum(value is None for row in sales for value in row.values()),
        "nulos_clientes": sum(value is None for row in clients for value in row.values()),
        "filas_finanzas_excluidas": len(raw_finance) - len(finances),
        "total_fuera_de_0_02": sum(
            abs(amount(row["Total"]) - row["Cantidad"] * amount(row["PrecioUnitario"]))
            > Decimal("0.02")
            for row in sales
        ),
        "cantidad_fuera_de_rango": sum(not 1 <= row["Cantidad"] <= 5 for row in sales),
        "precio_no_positivo": sum(row["PrecioUnitario"] <= 0 for row in sales),
        "cliente_huerfano": sum(row["ClienteID"] not in clients_by_id for row in sales),
        "conversiones_sobre_visitas": sum(x["ConversionesWeb2024"] > x["VisitasWeb2024"] for x in clients),
        "utilidad_fuera_de_0_02": sum(
            abs(amount(x["UtilidadNeta"]) - amount(x["Ingresos"]) + amount(x["CostoVentas"])
                + amount(x["GastosOperativos"])) > Decimal("0.02")
            for x in finances
        ),
        "retorno_fuera_de_0_0001": sum(
            abs(Decimal(str(x["RetornoInversion"])) - amount(x["UtilidadNeta"]) / amount(x["InversionesRealizadas"]))
            > Decimal("0.0001")
            for x in finances
        ),
        "region_venta_distinta": sum(x["Region"] != clients_by_id[x["ClienteID"]]["Region"] for x in sales),
        "equipo_ecommerce_ventas_fisicas": sum(
            "commerce" in x["Vendedor"].lower() and "física" in x["Canal"].lower() for x in sales
        ),
        "nombres_que_se_repiten": sum(n > 1 for n in repeats.values()),
        "filas_adicionales_mismo_nombre": sum(n - 1 for n in repeats.values() if n > 1),
        "clientes_con_nombre_repetido": sum(n for n in repeats.values() if n > 1),
    }
    raw = {
        "fuente": INPUT.name,
        "sha256": hashlib.sha256(INPUT.read_bytes()).hexdigest(),
        "fecha_primera_venta": str(date_range[0]),
        "fecha_ultima_venta": str(date_range[1]),
        "filas": {"ventas": len(sales), "clientes": len(clients), "finanzas": len(finances)},
        "integridad": integrity,
        "indicadores": {
            "ingresos": income, "utilidad": profit, "ventas": sales_total, "costo": cost,
            "gastos": expenses, "inversion": investment, "ordenes": orders, "clientes": active,
            "margen_bruto": ratio(income - cost, income), "margen_neto": ratio(profit, income),
            "roi": ratio(profit, investment), "flujo": cash, "indice_gastos": ratio(expenses, income),
            "conversion": ratio(conversions, visits), "visitas": visits, "conversiones": conversions,
            "ventas_por_cliente": ratio(sales_total, active), "ticket": ratio(sales_total, orders),
            "ventas_fraccion_ingresos": ratio(sales_total, income), "diferencia": income - sales_total,
        },
        "mensual": monthly,
        "canal": ranked(sales, "Canal"),
        "segmento": ranked(sales, "Segmento"),
        "categoria": ranked(sales, "Categoria"),
        "region": ranked(sales, "Region"),
        "producto": ranked(sales, "Producto"),
        "vendedor": ranked(sales, "Vendedor"),
        "cliente": ranked(sales, "ClienteID"),
        "segmento_categoria": ranked(sales, "Segmento y categoría"),
    }
    REPORTS.mkdir(parents=True, exist_ok=True)
    out = REPORTS / "conciliacion_excel_2024.json"
    out.write_text(json.dumps(raw, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")
    with (REPORTS / "analisis_mensual_2024.csv").open("w", newline="", encoding="utf-8-sig") as handle:
        keys = [key for key in monthly[0] if key != "crecimiento_segmento_categoria"]
        writer = csv.DictWriter(handle, keys, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(monthly)
    assert active == len(clients) == 120
    assert orders == len(sales) == 850
    assert len(finances) == 12
    assert not any(integrity[x] for x in (
        "ordenes_duplicadas", "clientes_duplicados_por_id", "nulos_ventas", "nulos_clientes",
        "total_fuera_de_0_02", "cantidad_fuera_de_rango", "precio_no_positivo", "cliente_huerfano",
        "conversiones_sobre_visitas", "utilidad_fuera_de_0_02", "retorno_fuera_de_0_0001",
    ))
    print(f"Excel verificado | {orders} órdenes | {len(clients)} clientes | {len(finances)} meses")
    print(f"Ventas USD {sales_total:,.2f} | ingresos USD {income:,.2f} | utilidad USD {profit:,.2f}")
    print(f"Visitas {visits:,} | conversiones {conversions:,} | sin infracciones en reglas duras")
    print(f"SHA-256: {raw['sha256']}")


if __name__ == "__main__":
    run()
