"""Dibuja el modelo dimensional y verifica las relaciones contra el DDL de la entrega."""

import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


HERE = Path(__file__).resolve().parent
SQL = HERE.parent / "02_sql"
bg, navy, teal = "#F4F7FA", "#152C42", "#16635E"
secondary, line, inactive = "#526578", "#CDDAE2", "#E8EEF2"
palette = ("#176A64", "#365785", "#8B4A28")
dim_tables = (
    ("DimTiempo", "TiempoKey", "Día / SCD 0"),
    ("DimCliente", "ClienteKey", "Versión de ClienteID / SCD 2"),
    ("DimProducto", "ProductoKey", "Producto / SCD 1"),
    ("DimCanal", "CanalKey", "Canal / SCD 1"),
    ("DimVendedor", "VendedorKey", "Equipo / SCD 1"),
    ("DimRegion", "RegionKey", "Región / SCD 1 por rol"),
)
facts = (
    ("FactVentas", "VentaKey", "Línea de orden"),
    ("FactFinanzasMensual", "FinanzasKey", "Un mes"),
    ("FactActividadWeb", "ActividadKey", "Cliente y ejercicio"),
)


def get_relationships():
    rels = {}
    for name in ("03_dimensiones.sql", "04_hechos.sql"):
        sql = (SQL / name).read_text(encoding="utf-8-sig")
        for table, ddl in re.findall(r"CREATE TABLE dbo\.(\w+)\s*\((.*?)\n\);", sql, re.S):
            for column, target, pk in re.findall(
                r"(\w+)\s+int NOT NULL(?:(?!,).)*?REFERENCES dbo\.(\w+)\((\w+)\)", ddl, re.I | re.S
            ):
                rels[table, target] = (column, pk)
    assert len(rels) == 11, f"Se esperaban 11 relaciones declaradas, hay {len(rels)}."
    return rels


def main():
    relations = get_relationships()
    picture = Image.new("RGB", (1700, 950), bg)
    draw = ImageDraw.Draw(picture)
    regular = "C:/Windows/Fonts/arial.ttf"
    bold = "C:/Windows/Fonts/arialbd.ttf"

    def text(x, y, string, size, fill=navy, emphasis=False):
        draw.text((x, y), string, font=ImageFont.truetype(bold if emphasis else regular, size), fill=fill)

    def box(x, y, width, height, fill, radius=13):
        draw.rounded_rectangle((x, y, x + width, y + height), radius=radius, fill=fill)

    text(70, 53, "DW_AndinaRetailCorp", 51, navy, True)
    text(70, 120, "Constelación dimensional y relaciones de clave foránea", 28, secondary)
    text(70, 235, "DIMENSIONES", 23, teal, True)
    text(70, 274, "Clave primaria y granularidad", 24, secondary)
    left = 425
    width = 398
    step = 411
    for i, (name, key, grain) in enumerate(facts):
        x = left + i * step
        box(x, 198, width, 109, palette[i])
        text(x + 20, 217, name, 31, "#FFFFFF", True)
        text(x + 20, 263, f"PK {key}   ·   {grain}", 20, "#FFFFFF")
    for j, (dimension, pk, grain) in enumerate(dim_tables):
        y = 325 + j * 76
        box(70, y, 335, 68, "#FFFFFF")
        text(83, y + 9, dimension, 26, navy, True)
        text(83, y + 39, f"{pk}   ·   {grain}", 16, secondary)
        for i, (fact, _, _) in enumerate(facts):
            x = left + i * step
            foreign = relations.get((fact, dimension))
            box(x, y, width, 68, "#FFFFFF" if foreign else inactive)
            if foreign:
                fk, _ = foreign
                role = {"FactVentas": " · venta", "FactActividadWeb": " · residencia"}.get(fact, "")
                if dimension != "DimRegion":
                    role = ""
                draw.line((x + 20, y + 34, x + 84, y + 34), fill=palette[i], width=3)
                draw.polygon(((x + 20, y + 34), (x + 29, y + 29), (x + 29, y + 39)), fill=palette[i])
                text(x + 94, y + 22, f"FK {fk}{role}", 23, palette[i], True)
    draw.line((70, 815, 1654, 815), fill=line, width=2)
    text(70, 832, "FK adicional", 23, teal, True)
    text(240, 832, "DimCliente.RegionResidenciaKey  →  DimRegion.RegionKey", 23, navy)
    text(70, 878, "Convención", 23, teal, True)
    text(240, 878, "Cada flecha representa N filas en el hecho por una clave de dimensión. Las celdas grises carecen de relación.", 23, navy)
    picture.save(HERE / "modelo_dimensional.png")


if __name__ == "__main__":
    main()
