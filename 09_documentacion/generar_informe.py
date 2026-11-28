"""Compone el informe DOCX a partir de la conciliación y las capturas disponibles."""

import csv
import json
import re
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
EVIDENCE = ROOT / "08_evidencias"
NUMBERS = json.loads((ROOT / "07_reportes/conciliacion_excel_2024.json").read_text(encoding="utf-8"))
ANNUAL = NUMBERS["indicadores"]
MONTHLY = NUMBERS["mensual"]
ROSTER = (
    ("Cortéz Montano", "José Francisco", "CM252750"),
    ("García Gómez", "José Ángel", "GG253638"),
    ("Henríquez Cañas", "Eduardo Ernesto", "HH132104"),
    ("Sosa Valadares", "Eduardo Alejandro", "SV251407"),
    ("Ruiz Ramos", "Julio Fernando", "RR252692"),
)
NAVY = "142C42"
TEAL = "16635E"
MUTED = "435568"
doc = Document()


def localized(x, places=2):
    return f"{float(x):,.{places}f}".translate(str.maketrans(",.", ".,"))


def usd(x):
    return f"USD {localized(x)}"


def pc(x):
    return "Sin base" if x is None else localized(float(x) * 100) + " %"


def color(hex_color):
    return RGBColor.from_string(hex_color)


def p(text="", style=None):
    return doc.add_paragraph(text, style)


def h(text, level=2):
    return doc.add_heading(text, level)


def table(cols, rows, widths=None):
    result = doc.add_table(rows=1, cols=len(cols))
    result.autofit = False
    widths = widths or [6.79 / len(cols)] * len(cols)
    for col, width in zip(result.columns, widths):
        col.width = Inches(width)
    for i, name in enumerate(cols):
        result.rows[0].cells[i].text = name
    repeat = OxmlElement("w:tblHeader")
    result.rows[0]._tr.get_or_add_trPr().append(repeat)
    for values in rows:
        cells = result.add_row().cells
        for i, item in enumerate(values):
            cells[i].text = str(item)
    for r, row in enumerate(result.rows):
        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        for i, cell in enumerate(row.cells):
            cell.width = Inches(widths[i])
            shade = OxmlElement("w:shd")
            shade.set(qn("w:fill"), NAVY if r == 0 else ("F0F5F8" if r % 2 else "FFFFFF"))
            cell._tc.get_or_add_tcPr().append(shade)
            for para in cell.paragraphs:
                para.style = doc.styles["Table Text"]
                for run in para.runs:
                    run.font.bold = r == 0
                    run.font.color.rgb = color("FFFFFF" if r == 0 else NAVY)
    p().paragraph_format.space_after = Pt(0)
    return result


def block(title):
    title = h(title, 1)
    title.paragraph_format.page_break_before = True


def section(title, text):
    h(title)
    p(text)


def field(paragraph, expression, display=""):
    simple = OxmlElement("w:fldSimple")
    simple.set(qn("w:instr"), expression)
    r = OxmlElement("w:r")
    t = OxmlElement("w:t")
    t.text = display
    r.append(t)
    simple.append(r)
    paragraph._p.append(simple)


def configure_styles():
    from docx.enum.style import WD_STYLE_TYPE

    sec = doc.sections[0]
    sec.page_width = Inches(8.5)
    sec.page_height = Inches(11)
    sec.top_margin = Inches(0.73)
    sec.bottom_margin = Inches(0.75)
    sec.left_margin = sec.right_margin = Inches(0.855)
    sec.header_distance = sec.footer_distance = Inches(0.35)
    sec.different_first_page_header_footer = True
    sizes = {
        "Normal": (11, NAVY, 8, 0), "Title": (29, "000000", 19, 0),
        "Subtitle": (13, TEAL, 13, 0), "Heading 1": (20, NAVY, 17, 0),
        "Heading 2": (14, TEAL, 6, 11), "Heading 3": (11, NAVY, 4, 6),
        "Table Text": (9.6, NAVY, 5, 5), "Figure Text": (9.4, MUTED, 9, 1),
        "Figure Title": (10.5, NAVY, 3, 7), "Running Text": (8.5, MUTED, 0, 0),
        "Technical": (8.7, NAVY, 5, 2),
    }
    for name, (size, hue, after, before) in sizes.items():
        if name not in doc.styles:
            doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        style = doc.styles[name]
        style.font.name = "Aptos" if name != "Technical" else "Consolas"
        style.font.size = Pt(size)
        style.font.color.rgb = color(hue)
        style.font.bold = name in {"Heading 1", "Heading 2", "Heading 3", "Figure Title"}
        fmt = style.paragraph_format
        fmt.space_after = Pt(after)
        fmt.space_before = Pt(before)
        fmt.line_spacing = 1.15 if name == "Normal" else 1.04
        if name == "Title":
            props = style.element.get_or_add_pPr()
            for old_border in props.findall(qn("w:pBdr")):
                props.remove(old_border)
            border = OxmlElement("w:pBdr")
            bottom = OxmlElement("w:bottom")
            bottom.set(qn("w:val"), "nil")
            border.append(bottom)
            props.append(border)
    doc.styles["Figure Title"].paragraph_format.keep_with_next = True
    doc.styles["Figure Text"].paragraph_format.keep_together = True
    normal_rpr = doc.styles["Normal"].element.get_or_add_rPr()
    lang = OxmlElement("w:lang")
    lang.set(qn("w:val"), "es-SV")
    normal_rpr.append(lang)
    heading = sec.header.paragraphs[0]
    heading.style = doc.styles["Running Text"]
    heading.add_run("UNIVERSIDAD DON BOSCO  /  DATAWAREHOUSE Y MINERÍA DE DATOS")
    footer = sec.footer.paragraphs[0]
    footer.style = doc.styles["Running Text"]
    footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    footer.add_run("DMD941  ·  Fase 2   /   ")
    field(footer, "PAGE", "2")
    doc.core_properties.author = "Equipo de Andina Retail Corp | DMD941 | Universidad Don Bosco"
    doc.core_properties.title = "Implementación del Datawarehouse y Análisis Financiero Comercial de Andina Retail Corp"
    doc.core_properties.subject = "Proyecto de Cátedra Fase 2, ciclo 02-2026"


def cover():
    top = p("UNIVERSIDAD DON BOSCO", "Subtitle")
    top.paragraph_format.space_before = Pt(48)
    p("Ingeniería en Ciencias de la Computación")
    p("Datawarehouse y Minería de Datos (DMD941)   ·   Ciclo 02-2026")
    title = p("Implementación del Datawarehouse y Análisis Financiero Comercial de Andina Retail Corp", "Title")
    title.paragraph_format.space_before = Pt(45)
    p("Proyecto de Cátedra Fase 2", "Subtitle")
    gap = p("Docente · Ing. Katherine Vigil")
    gap.paragraph_format.space_before = Pt(27)
    table(("Apellidos", "Nombres", "Carné"), ROSTER, (2.6, 2.53, 1.66))
    p("Noviembre de 2026")


def contents():
    title = p("Índice", "Title")
    title.paragraph_format.page_break_before = True
    field(p(), 'TOC \\o "1-1" \\h \\z \\u', "Actualice el índice con F9 en Word.")
    section("Resumen", f"El Datawarehouse consolida 850 órdenes, 120 clientes y 12 meses financieros del ejercicio 2024. Los ingresos contables fueron {usd(ANNUAL['ingresos'])}, con utilidad neta de {usd(ANNUAL['utilidad'])}. La muestra transaccional alcanzó {usd(ANNUAL['ventas'])}. Los dos importes se concilian con su propia fuente y habilitan análisis distintos.")


def introduction():
    block("1 Documentación y presentación")
    section("Antecedentes y problema", "Andina Retail Corp es una cadena minorista de Centroamérica que comercializa electrónica, cómputo, línea blanca y artículos del hogar mediante tiendas físicas y comercio electrónico. Finanzas seguía su estado mensual y Ventas consultaba órdenes y clientes en hojas separadas. La dispersión dificultaba reproducir reportes, auditar las diferencias y comparar períodos con fórmulas comunes.")
    section("Objetivo general", "Implementar un Datawarehouse para integrar los datos financieros y comerciales de 2024 y generar indicadores que ayuden a Finanzas y Ventas a decidir con información trazable.")
    section("Objetivos específicos", "Verificar la calidad del archivo, cargar una constelación dimensional repetible, conciliar 12 KPIs, habilitar consultas multidimensionales y tableros, y caracterizar el comportamiento de compra y navegación mediante K-means.")
    section("Alcance y unidad de observación", "El estado financiero cubre enero a diciembre de 2024. Ventas contiene una muestra de órdenes entre el 1 de enero y el 20 de diciembre. La actividad web resume el año por cliente. El diseño conserva esas tres granularidades y excluye la integración en tiempo real y las inferencias sobre operaciones ajenas a la muestra.")
    section("Solución", "El libro original se archiva con su huella SHA-256. El ETL prepara el staging, aplica validaciones y carga dimensiones y hechos en SQL Server 2022. Los grupos de medidas de SSAS consultan la capa dimensional. Power BI consume el almacén mediante Power Query y DAX. K-means publica una asignación por ClienteID para el análisis de comportamiento.")


def collection():
    block("2 Recolección y preparación de datos")
    table(("Hoja", "Grano y tipo", "Registros y destino"), [
        ("Contexto", "Descripción del caso y campos", "Referencia de alcance"),
        ("Ventas", "Orden. Fecha ISO de origen, identificadores, textos, unidades, importes USD", "850. FactVentas y dimensiones comerciales"),
        ("Clientes", "ClienteID. Textos, fecha ISO y conteos web anuales", "120. DimCliente y FactActividadWeb"),
        ("Finanzas_Mensual", "Mes en español, saldos USD y razón de ROI", "15 líneas físicas. 12 meses a FactFinanzasMensual"),
    ], (1.35, 2.69, 2.75))
    section("Perfilado y observaciones", "Las hojas de ventas y clientes no tienen nulos en campos de negocio ni duplicados de llave. El método de rango intercuartílico con 1,5 IQR señaló 30 totales de orden, 3 conteos de conversiones, 2 ingresos contables, 1 costo y 2 gastos para revisión. Conservamos esos valores porque superaron las reglas de validez y reflejan variabilidad de la muestra.")
    table(("Regla", "Aplicación", "Resultado observado"), [
        ("1", "Excluir blancos y notas financieras", "2 filas vacías y 1 nota separadas de los 12 meses"),
        ("2", "Convertir mes al primer día de 2024", "12 períodos válidos"),
        ("3", "Convertir Fecha y FechaRegistro a date", "Cero fechas inválidas"),
        ("4", "Conservar los roles de región", "638 ventas difieren de la residencia indicada"),
        ("5", "Marcar equipo E-commerce en tienda física", "112 ventas conservadas con FlagCalidad"),
        ("6", "Identificar por ClienteID", "25 nombres compartidos, 56 clientes y 31 repeticiones adicionales"),
        ("7", "Conciliar contabilidad y muestra por separado", f"La muestra es {pc(ANNUAL['ventas_fraccion_ingresos'])} de ingresos"),
    ], (0.6, 2.9, 3.29))

    block("2.1 Ejecución del ETL y validación")
    p("La zona de staging recibe Ventas, Clientes y Finanzas. La transformación convierte fechas, elimina espacios en claves de negocio, valida importes, calcula atributos y conserva alertas. Las dimensiones se cargan antes que los hechos para resolver cada clave. La validación final compara conteos, totales y relaciones contra el origen.")
    section("Registro y control", "etl_Bitacora registra el inicio, el fin, la duración, las filas extraídas y cargadas, las excluidas o rechazadas, las alertas y el estado. etl_Errores conserva el motivo y la clave de origen. El ETL de Python ofrece una ruta de validación reproducible con procedimientos SQL compartidos.")
    p("El paquete compatible se ejecutó mediante DTExec 17.0.1000.7 con salida 0. Excel Source, Data Conversion y OLE DB Destination movieron 850 órdenes, 120 clientes y 15 filas financieras a staging. Execute SQL Task invocó los procedimientos de transformación y búsqueda de claves. La bitácora completó 982 filas de hechos, tres exclusiones y cero rechazos.")
    p("La variante con Derived Column, Lookup y Conditional Split quedó construida. DTExec 17 requirió la edición Standard o superior para ejecutarla fuera de SSDT. El ejecutor 16.0 informó que su período de evaluación había caducado. Los archivos de ejecución y diagnóstico permiten reproducir ambos resultados.")
    table(("Tabla", "Esperado", "Tabla", "Esperado"), [
        ("DimTiempo", "366", "DimVendedor", "5"),
        ("DimCliente", "120", "DimRegion", "4"),
        ("DimProducto", "20", "FactVentas", "850"),
        ("DimCanal", "2", "FactFinanzasMensual", "12"),
        ("", "", "FactActividadWeb", "120"),
    ], (2.12, 1.1, 2.4, 1.17))
    section("Reglas de aceptación", "La conciliación verifica Cantidad entre 1 y 5, PrecioUnitario positivo, Total igual a Cantidad por PrecioUnitario con tolerancia de USD 0,02, ClienteID válido, conversiones menores o iguales a visitas, utilidad contable con tolerancia de USD 0,02 y ROI con tolerancia de 0,0001 en proporción. Las cifras conservan sus escalas monetarias y se comprueban antes de consumirlas.")
    section("Diferencia entre fuentes", f"La distancia entre los totales de contabilidad y ventas es {usd(ANNUAL['diferencia'])}. El estado mensual y la muestra de órdenes tienen cobertura, propósitos y granularidades distintos. La cuantificación de esta diferencia sirve para documentar el alcance sin ajustar importes de ninguna fuente.")


def kpis():
    block("3 Cálculo de KPIs")
    p("Se mantienen las fórmulas de la Fase 1. Las razones se calculan con numeradores y denominadores agregados. Las divisiones sin base y enero de 2024 para los crecimientos comparativos se muestran en blanco. Las metas de esta fase son académicas y se proponen para el seguimiento.")
    annual_rows = [
        ("1 Margen bruto", "(Σ ingresos − Σ costo) / Σ ingresos", pc(ANNUAL["margen_bruto"]), "≥ 42 %", "Bajo meta"),
        ("2 Margen neto", "Σ utilidad / Σ ingresos", pc(ANNUAL["margen_neto"]), "≥ 27 %", "Bajo meta"),
        ("3 ROI", "Σ utilidad / Σ inversión", pc(ANNUAL["roi"]), "≥ 110 %", "Bajo meta"),
        ("4 Flujo de caja", "Σ flujo de caja", usd(ANNUAL["flujo"]), "≥ USD 450.000", "Cumple"),
        ("5 Gastos operativos", "Σ gastos / Σ ingresos", pc(ANNUAL["indice_gastos"]), "≤ 15 %", "Cumple"),
        ("7 Conversión web", "Σ conversiones / Σ visitas", pc(ANNUAL["conversion"]), "≥ 10 %", "Bajo meta"),
        ("8 Ventas por cliente", "Σ total / clientes compradores distintos", usd(ANNUAL["ventas_por_cliente"]), "≥ USD 6.000", "Bajo meta"),
        ("9 Ticket promedio", "Σ total / órdenes distintas", usd(ANNUAL["ticket"]), "≥ USD 850", "Bajo meta"),
    ]
    table(("KPI", "Fórmula", "Base 2024", "Meta", "Estado"), annual_rows, (1.45, 1.94, 1.19, 1.19, 1.02))
    growth_income = max(MONTHLY[1:], key=lambda x: x["crecimiento_ingresos"])
    growth_sales = max(MONTHLY[1:], key=lambda x: x["crecimiento_ventas"])
    share = {name: float(value) / float(ANNUAL["ventas"]) for name, value in NUMBERS["canal"].items()}
    table(("KPI", "Fórmula y corte", "Resultado", "Meta propuesta"), [
        ("6 Crecimiento de ingresos", "(Mes actual − mes previo) / mes previo", f"{growth_income['mes']} {pc(growth_income['crecimiento_ingresos'])}", "≥ 5 %. Noviembre cumple."),
        ("10 Crecimiento de ventas", "(Período actual − anterior) / anterior", f"{growth_sales['mes']} {pc(growth_sales['crecimiento_ventas'])}", "≥ 5 %. Octubre cumple."),
        ("11 Participación de canal", "Σ ventas canal / Σ ventas de todos los canales", f"Tienda física {pc(share['Tienda física'])}\nE-commerce {pc(share['E-commerce'])}", "40–60 %. Ambos cumplen."),
        ("12 Ventas por segmento y categoría", "Σ Total en el segmento y categoría vigentes", f"Pyme / Línea Blanca {usd(NUMBERS['segmento_categoria']['Pyme / Línea Blanca'])}", "≥ 5 % mensual. Pyme / Línea Blanca en noviembre creció 15,50 % y cumple."),
    ], (1.58, 1.82, 1.65, 1.74))

    block("3.1 Origen de los indicadores y uso empresarial")
    table(("Indicador y fuente", "Interpretación y uso"), [
        ("1 Margen bruto · Finanzas", "Mide lo que queda de cada dólar tras costo de ventas. Seguir el costo relativo antes de ajustar compras o descuentos."),
        ("2 Margen neto · Finanzas", "Mide utilidad luego de costos y gastos. Comparar meses con ingresos y estructura de gastos similares."),
        ("3 ROI · Finanzas", "Relaciona utilidad con inversión del período. Evaluar junto con los desembolsos en USD y su horizonte."),
        ("4 Flujo de caja · Finanzas", "Cuantifica liquidez acumulada. Usar la serie mensual para planificar obligaciones."),
        ("5 Gastos operativos · Finanzas", "Controla el peso de los gastos sobre ingresos. Alertar si la razón supera 15 %."),
        ("6 Crecimiento de ingresos · Finanzas", "Compara con el mes calendario previo. Señala variaciones para el presupuesto, con enero sin referencia."),
        ("7 Conversión web · Actividad Web", "Hubo 2.285 conversiones y 25.374 visitas anuales. Medir reducción de fricción del sitio con una prueba controlada."),
        ("8 Ventas por cliente · Ventas y Cliente", "Relaciona la muestra con sus compradores. Usar ClienteID para respetar versiones históricas."),
        ("9 Ticket promedio · Ventas", "Relaciona el importe de muestra con las órdenes. Permite evaluar campañas de venta cruzada."),
        ("10 Crecimiento de ventas · Ventas y Tiempo", "Describe variaciones de la muestra por período. Revisar cobertura comparable en diciembre."),
        ("11 Participación por canal · Ventas y Canal", "El denominador elimina el filtro de canal y conserva los demás filtros compatibles."),
        ("12 Ventas por segmento/categoría · Ventas, Cliente y Producto", "Pyme y Línea Blanca lideran por separado. Su cruce es una prioridad para comprobar disponibilidad y demanda."),
    ], (2.62, 4.17))

    block("3.2 Implementación de consultas SQL y medidas DAX")
    p("02_sql/08_kpis.sql contiene la ejecución de los doce indicadores. Las consultas mensuales enlazan el mes calendario inmediato y las de comercio agrupan la muestra por cliente, orden, canal, segmento y categoría. 05_powerbi/medidas_dax.txt conserva las expresiones del modelo y los estados de seguimiento.")
    h("Consulta de margen neto")
    p("SELECT SUM(UtilidadNeta) / NULLIF(SUM(Ingresos), 0) AS MargenNeto\nFROM dbo.FactFinanzasMensual", "Technical")
    h("Medidas DAX equivalentes")
    p("Margen neto = DIVIDE([Utilidad neta], [Ingresos contables])\nTicket promedio = DIVIDE([Ventas transaccionales], [Órdenes])", "Technical")
    table(("KPIs", "Patrón T-SQL", "Patrón DAX"), [
        ("1, 2, 3, 5", "SUM de fuentes financieras y NULLIF", "DIVIDE sobre agregados"),
        ("4", "SUM(FlujoCaja)", "SUM de la columna de flujo"),
        ("6, 10", "LEFT JOIN con DATEADD al mes anterior", "Importe del período anterior con preservación de filtros válidos"),
        ("7", "SUM de conversiones / SUM de visitas", "DIVIDE([Conversiones web], [Visitas web])"),
        ("8, 9", "COUNT(DISTINCT ClienteID / OrdenID)", "Compradores distintos y órdenes distintas"),
        ("11", "SUM OVER en el conjunto de canales", "CALCULATE y eliminación del filtro de canal"),
        ("12", "GROUPING SETS para totales y cruces", "Medida de ventas en una matriz Segmento por Categoría"),
    ], (0.96, 2.93, 2.9))
    section("Reproducción por indicador", "El script 08_kpis.sql identifica cada indicador por número y conserva la consulta completa con su fuente. El archivo medidas_dax.txt permite copiar las expresiones completas, incluidos los cálculos comparativos y de cumplimiento. Los alias de ambos archivos se corresponden con el resultado de las tablas y figuras.")
    section("Interpretación de los semáforos", "Verde identifica cumplimiento, amarillo cercanía a la meta y rojo una desviación mayor. Las metas monetarias de ventas por cliente y flujo se interpretan en su período definido. La ausencia de base histórica se mantiene sin estado.")


def tools_section(status):
    block("4 Aplicación de herramientas y técnicas")
    section("SQL Server Analysis Services", "El cubo Andina Retail, en OLAP_AndinaRetailCorp, usa almacenamiento MOLAP y el origen relacional DW_AndinaRetailCorp. La vista de origen conserva relaciones entre las tablas, con vistas que materializan las claves de mes y año para registrar explícitamente los granos soportados por cada grupo.")
    table(("Grupo", "Atributo temporal", "Dimensiones de negocio"), [
        ("Ventas", "Día", "Cliente, Producto, Canal, Vendedor y Región de venta"),
        ("Finanzas", "Mes", "Tiempo. Importes contables por mes y niveles superiores."),
        ("Actividad Web", "Año", "Cliente, Región de residencia. Métricas acumuladas del ejercicio."),
    ], (1.32, 1.45, 4.02))
    section("Jerarquías y análisis", "Tiempo organiza Año, Semestre, Trimestre, Mes y Día. Producto organiza Categoría y Producto. Cliente organiza Segmento y Cliente. El catálogo de consultas MDX permite bajar de año a mes, resumir por trimestre, seleccionar un canal, cruzar categoría con canal y evaluar la rentabilidad financiera.")
    section("Procesamiento y validación", status.get("olap", "Consulte el estado y la bitácora de procesamiento en 04_olap."))
    section("Modelo de Power BI", status.get("powerbi", "El modelo consume SQL Server y conserva las relaciones unidireccionales entre dimensiones y hechos."))

    block("4.1 Segmentación de clientes mediante K-means")
    p("Se construye una fila por ClienteID. Los importes se suman antes de unir la actividad web, con el fin de que añadir visitas y conversiones no replique órdenes. Las cinco variables son importe comprado, número de órdenes, ticket promedio, visitas web y tasa de conversión. StandardScaler las centra y escala antes de entrenar.")
    section("Selección del número de grupos", status.get("mineria", "El notebook compara la inercia y el promedio de Silhouette y documenta el número de grupos seleccionado."))
    section("Evaluación", "El codo muestra rendimientos decrecientes al añadir centroides. Silhouette mide cohesión dentro del grupo y distancia respecto a otros grupos. PCA proyecta cinco variables estandarizadas a dos ejes para inspección visual. La figura representa proximidades aproximadas y la separación se evalúa sobre las cinco variables de entrenamiento.")
    section("Reproducibilidad", "El script y el notebook utilizan una semilla fija. Los centroides se transforman de vuelta a sus escalas originales. La asignación por ClienteID y los perfiles se exportan para utilizarse en Power BI sin unirlos directamente con la tabla de ventas.")
    if status.get("perfiles"):
        table(("Grupo", "Clientes", "Interpretación y aplicación"), status["perfiles"], (2.13, 0.77, 3.89))


def design(status):
    block("5 Especificaciones finales del diseño")
    p("La arquitectura sigue tres zonas. En origen permanece el Excel. Staging recibe los datos y separa los registros de control. La capa dimensional alimenta SQL analítico, el cubo SSAS, Power BI y la segmentación. Las llaves sustitutas permiten versiones de cliente e integridad referencial sin resolver uniones por nombre.")
    section("Constelación y tipos SCD", "DimTiempo conserva un día por fila y opera como SCD 0. DimCliente opera como SCD 2 con vigencias e indicador de versión actual. DimProducto, DimCanal, DimVendedor y DimRegion actualizan sus atributos como SCD 1. Región se usa como región de venta o residencia según el hecho.")
    section("Cambios respecto a Fase 1", "Se añadieron vigencias y EsActual a DimCliente. SSAS separa la actividad web en su propio grupo y fija el grano anual. El modelo evita atribuir saldos contables a productos o canales. En Power BI la conexión al esquema relacional permite controlar por separado la fecha diaria, el mes financiero y la cobertura web. Las vistas SQL permiten rastrear estas decisiones.")
    section("Restricciones", "Los hechos tienen claves foráneas hacia dimensiones, claves naturales únicas para la orden o el período y verificaciones CHECK para reglas de fechas, importes y actividad web. Las relaciones se propagan de dimensión a hecho. Los elementos staging y control son operativos y quedan fuera de la navegación analítica.")
    if status.get("carga"):
        p(status["carga"])
    diagram = ROOT / "07_reportes/modelo_dimensional.png"
    if diagram.is_file():
        block("5.1 Diagrama de relaciones")
        figure(diagram, "Constelación dimensional implementada",
               "El diagrama identifica las llaves foráneas, los granos y los roles de DimRegion.",
               "Los tres hechos se analizan mediante llaves conformadas y preservan su grano.",
               0, 4.0)
        section("Control de cardinalidades", "Las once relaciones de negocio se verificaron con claves activas y sin huérfanos. Un hecho puede tener muchas filas que referencian una dimensión. etl_Errores se relaciona adicionalmente con la bitácora de carga para rastrear incidencias, fuera de la constelación.")
        section("Cortes analíticos", "FactFinanzasMensual usa el primer día como representante del mes y FactActividadWeb usa el 31 de diciembre para el cierre anual. Capa semántica y cubo publican esos granos como mes y año. El diagrama representa las claves físicas de SQL Server.")

    block("5.2 Diccionario y reglas de relación")
    table(("Tabla", "Llaves y columnas principales", "Grano y comportamiento"), [
        ("DimTiempo", "TiempoKey, Fecha, Día, DíaSemana, Mes, NombreMes, Trimestre, Semestre, Año", "Día. SCD 0. Clave YYYYMMDD."),
        ("DimCliente", "ClienteKey, ClienteID, Nombre, Segmento, RegionResidenciaKey, Región, FechaRegistro, AntiguedadAnios, VigenciaDesde, VigenciaHasta, EsActual", "Versión de ClienteID. SCD 2."),
        ("DimProducto", "ProductoKey, NombreProducto, Categoria, PrecioReferencia", "Producto. SCD 1."),
        ("DimCanal", "CanalKey, NombreCanal", "Canal. SCD 1."),
        ("DimVendedor", "VendedorKey, NombreEquipo, Sede", "Equipo. SCD 1."),
        ("DimRegion", "RegionKey, NombreRegion", "Región. SCD 1, dos roles de uso."),
        ("FactVentas", "VentaKey, OrdenID y seis FK. Cantidad, PrecioUnitario, Total y FlagCalidad", "Línea por orden. Total USD."),
        ("FactFinanzasMensual", "FinanzasKey, TiempoKey, Ingresos, CostoVentas, GastosOperativos, UtilidadNeta, FlujoCaja, InversionesRealizadas y RetornoInversion", "Mes. Primer día como clave representativa. ROI se recalcula."),
        ("FactActividadWeb", "ActividadKey, ClienteKey, TiempoKey, RegionKey, VisitasWeb y ConversionesWeb", "Cliente y ejercicio. Cierre 31/12."),
        ("stg_Ventas, stg_Clientes, stg_Finanzas", "Campos de origen y metadatos de carga", "Extracción de las tres hojas."),
        ("etl_Bitacora y etl_Errores", "Identificador de ejecución, estado, conteos, marcas de tiempo, clave y detalle", "Control por ejecución y por incidencia."),
    ], (1.56, 3.57, 1.66))


def findings(status):
    block("6 Generación de reportes y análisis")
    table(("Página", "Contenido y decisión"), [
        ("Resumen ejecutivo", "Saldos contables, ventas de muestra, clientes, órdenes, margen, ROI y tendencias. Prioriza alertas antes de abrir análisis detallado."),
        ("Financiero", "Ingresos, costos, gastos, utilidad, flujo, crecimiento, márgenes y ROI. Permite revisar presupuestos y evolución mensual."),
        ("Comercial", "Ventas por producto, canal, región, vendedor y segmento, con ticket y variación mensual. Orienta inventario y campañas."),
        ("Clientes y segmentación", "Actividad web anual, compradores de mayor valor y perfiles K-means. Orienta pilotos de conversión y fidelización."),
    ], (1.76, 5.03))
    section("Finanzas y presupuesto", "Noviembre alcanzó USD 258.969,71 de ingresos y USD 65.903,20 de utilidad, los máximos del año. Los ingresos aumentaron 45,65 % frente a octubre, aunque el margen neto de noviembre fue 25,45 %. Junio obtuvo el mayor margen neto, 29,73 %, y octubre el mayor ROI, 143,04 %. Conviene revisar conjuntamente el volumen y la rentabilidad para planificar la siguiente temporada.")
    section("Liquidez y riesgos", "El flujo anual superó la referencia académica por USD 917,68. Marzo tuvo el menor flujo, USD 26.346,22, y el menor ROI, 76,89 %. Diciembre tuvo los mayores gastos operativos del ejercicio, USD 39.756,11. Finanzas puede revisar los egresos y contrastarlos con el calendario de compras y obligaciones antes de ajustar el presupuesto.")
    section("Demanda de la muestra", "Línea Blanca aportó USD 236.368,28 y la Región Occidental USD 192.157,50. Tienda física representó el 56,00 % y Pyme generó USD 278.173,84. CLI-0053 encabezó la muestra individual con USD 16.897,11, seguido por CLI-0092 con USD 13.631,43. Estos cortes permiten seleccionar productos y clientes para pilotos de inventario y fidelización.")
    section("Evolución comercial", "Octubre registró USD 73.498,40, el mayor total mensual, con un alza intermensual de 49,08 %. Diciembre presenta 41 órdenes hasta el día 20. Para una comparación de cierre conviene igualar ventanas de observación o esperar la cobertura del mes completo.")

    block("6.1 Serie mensual y acciones propuestas")
    table(("Mes", "Ingresos USD", "Utilidad USD", "Ventas USD", "Variación ing.", "Variación ventas"), [
        (row["mes"], localized(row["ingresos"]), localized(row["utilidad"]), localized(row["ventas"]),
         pc(row["crecimiento_ingresos"]), pc(row["crecimiento_ventas"]))
        for row in MONTHLY
    ], (1.1, 1.25, 1.17, 1.19, 1.01, 1.07))
    section("Propuestas para Finanzas", "Probar un calendario de caja para los meses que se acerquen a los mínimos observados. Revisar el costo de ventas en períodos de alto volumen y comparar la respuesta de margen ante condiciones comerciales equivalentes.")
    section("Propuestas para Ventas", "Contrastar disponibilidad y pedidos de Línea Blanca en Región Occidental y Central. Diseñar una prueba A/B para clientes con visitas frecuentes y bajo gasto, con métricas de conversión, ticket y retención. Medir campañas de alto valor con grupos de comparación y una ventana fija.")
    section("Limitaciones de interpretación", "Los datos agregados de actividad web no permiten reconstruir recorridos, conversiones mensuales ni causalidad. Los cortes comerciales describen una muestra. Los grupos K-means apoyan hipótesis que deben comprobarse con compra futura y nuevas observaciones.")


def closing(status):
    block("Cronograma y pruebas finales")
    p("La propuesta previó seis semanas de trabajo, del 19 de octubre al 27 de noviembre de 2026. La semana del 16 de noviembre se reservó para Power BI y K-means en paralelo. El cuadro presenta hitos previstos y la ejecución que puede fecharse a partir de los archivos y bitácoras de esta fase.")
    rows = [
        ("Entorno y DDL", "Inicio del plan, 19 de octubre", "Instancias, permisos y DDL verificados en la sesión del 25/11/2026."),
        ("ETL y carga", "Primer checkpoint aproximado, 30 de octubre", status.get("cronograma_carga", "Consulte marcas cronológicas en 03_etl/logs.")),
        ("KPIs y técnicas", "Segundo checkpoint aproximado, 13 de noviembre", "Conciliación independiente y ejecución técnica en la sesión del 25/11/2026."),
        ("Power BI y K-means", "Semana del 16 de noviembre", "Desarrollo y comprobación de componentes durante la sesión del 25/11/2026."),
        ("Informe y defensa", "Cierre, 27 de noviembre", "Informe y material de defensa preparados. Grabación y publicación a cargo del equipo."),
    ]
    table(("Hito", "Planificación", "Ejecución documentada"), rows, (1.5, 2.25, 3.04))
    h("Pruebas de aceptación")
    p(status.get("pruebas", "La matriz de 11_pruebas registra el estado, el método y las referencias a cada verificación."))
    p("El libro original y su copia de trabajo se compararon por SHA-256. Las comprobaciones cubren conteos, suma por origen, reglas de referencia, recarga de hechos, granos, KPIs, integridad de las evidencias y repetibilidad del modelo.")
    p("Video de defensa · " + status.get("video_url", "[Insertar aquí el enlace cuando el equipo termine de grabar y publicar el video]."))

    block("Conclusiones y referencias")
    section("Conclusiones", f"El Datawarehouse permite conciliar una muestra de 850 órdenes con su fuente y analizar 12 meses contables por separado. Los indicadores anuales de margen neto ({pc(ANNUAL['margen_neto'])}) y conversión web ({pc(ANNUAL['conversion'])}) quedan ligeramente por debajo de las metas académicas de 27 % y 10 %. La granularidad explícita y la bitácora permiten rastrear esos resultados hasta los hechos correspondientes.")
    section("Recomendaciones", "Extender la cobertura de órdenes a cierres comparables, incorporar series de eventos web con fecha si se necesitan análisis mensuales y validar los segmentos con indicadores futuros de respuesta a campañas. Establecer metas de gestión con Finanzas y Ventas antes de aplicar el semáforo como criterio operativo.")
    h("Referencias")
    for item in (
        "Equipo Andina Retail Corp. (2026). Análisis Financiero Comercial de Andina Retail Corp. Proyecto de Cátedra Fase 1. Universidad Don Bosco.",
        "Universidad Don Bosco. (2026). Datawarehouse y Minería de Datos. Guías del proyecto de cátedra, Fases 1 y 2.",
        "Kimball, R. y Ross, M. (2013). The Data Warehouse Toolkit (3.ª ed.). Wiley.",
        "Microsoft. Paquetes de SQL Server Integration Services. https://learn.microsoft.com/sql/integration-services/integration-services-ssis-packages",
        "Microsoft. Objetos de cubo en Analysis Services. https://learn.microsoft.com/analysis-services/multidimensional-models-olap-logical-cube-objects/cube-objects-analysis-services-multidimensional-data",
        "Microsoft. Esquema en estrella y modelos semánticos en Power BI. https://learn.microsoft.com/power-bi/guidance/star-schema",
        "Scikit-learn. Selecting the number of clusters with silhouette analysis on KMeans clustering. https://scikit-learn.org/stable/auto_examples/cluster/plot_kmeans_silhouette_analysis.html",
    ):
        p(item)
    h("Repositorios técnicos")
    p("El README del proyecto incluye las dependencias, los comandos de instalación y ejecución, el orden de carga y los pasos para repetir la demostración. CONTROL_EVIDENCIAS.md registra figuras y pendientes.")


def figure(path, title, technical, interpretation, number, max_height, new_page=False):
    label = f"Figura {number}. {title}" if number else f"Diagrama. {title}"
    heading = p(label, "Figure Title")
    heading.paragraph_format.page_break_before = new_page
    with Image.open(path) as image:
        width, height = image.size
    image_para = p()
    image_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    image_para.paragraph_format.keep_with_next = True
    image_para.paragraph_format.space_after = Pt(2)
    shape = image_para.add_run().add_picture(str(path), width=Inches(min(6.79, max_height * width / height)))
    shape._inline.docPr.set("descr", f"{title}. {technical}")
    p(f"{technical} {interpretation} Fuente de elaboración propia.", "Figure Text")


def add_appendix():
    catalog_path = HERE / "catalogo_evidencias.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8")) if catalog_path.exists() else {}
    figure_number = 0
    index = []
    for directory in sorted(EVIDENCE.glob("[0-9][0-9]_*")):
        files = sorted(file for file in directory.iterdir() if file.suffix.lower() in {".png", ".jpg", ".jpeg"})
        if not files:
            continue
        block(f"Anexo {directory.name[:2]} {catalog.get(directory.name, {}).get('titulo', directory.name[3:].replace('_', ' ').upper())}")
        for i, path in enumerate(files):
            figure_number += 1
            key = path.relative_to(EVIDENCE).as_posix()
            evidence = catalog.get(key)
            if evidence is None:
                raise ValueError(f"Falta la ficha de figura: {key}")
            figure(path, evidence["titulo"], evidence["tecnica"], evidence["interpretacion"], figure_number, 3.48,
                   new_page=bool(i and i % 2 == 0))
            index.append((figure_number, key, evidence["titulo"], evidence["tecnica"], evidence["interpretacion"]))
    with (HERE / "indice_evidencias.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(("figura", "archivo", "titulo", "explicacion", "interpretacion"))
        writer.writerows(index)


def main():
    status_path = HERE / "estado_verificado.json"
    status = json.loads(status_path.read_text(encoding="utf-8")) if status_path.exists() else {}
    configure_styles()
    cover()
    contents()
    introduction()
    collection()
    kpis()
    tools_section(status)
    design(status)
    findings(status)
    closing(status)
    add_appendix()
    doc.save(HERE / "Informe_Fase2_AndinaRetailCorp.docx")


if __name__ == "__main__":
    main()
