"""Genera el registro y verifica la integración de los archivos en el informe."""

import csv
import hashlib
import re
from pathlib import Path
from zipfile import ZipFile

from PIL import Image
from pypdf import PdfReader


ROOT = Path(__file__).resolve().parents[1]
DOCS = Path(__file__).resolve().parent
EV = ROOT / "08_evidencias"
INDEX = DOCS / "indice_evidencias.csv"

CAPTURE_SOURCES = {
    "01_excel": "Microsoft Excel, captura de ventana de solo lectura.",
    "02_sql_server": "SQL Server Management Studio y SQL Server 2022.",
    "03_etl_ssis": "Paquete SSIS, DTExec y bitácora del Datawarehouse.",
    "04_validaciones": "Consultas de SQL Server y comprobación de datos.",
    "05_kpis": "Consultas T-SQL ejecutadas sobre la instancia.",
    "06_olap_ssas": "PowerShell y AMO para metadatos, ADOMD.NET para consultas ejecutadas y SSMS conectado a SSAS.",
    "07_powerbi": "Power BI Desktop, Power Query, relaciones y filtros interactivos.",
    "08_kmeans": "Notebook ejecutado en JupyterLab, abierto en Microsoft Edge.",
    "09_pruebas_finales": "Pruebas integradas sobre datos cargados y salida del modelo serializado.",
}


def main():
    with INDEX.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    paths = {
        p.relative_to(EV).as_posix()
        for d in EV.glob("[0-9][0-9]_*")
        for p in d.iterdir()
        if p.suffix.lower() in {".png", ".jpg", ".jpeg"}
    }
    if paths != {row["archivo"] for row in rows}:
        raise ValueError("El inventario de imágenes difiere del índice generado para el informe.")
    with ZipFile(DOCS / "Informe_Fase2_AndinaRetailCorp.docx") as archive:
        embedded = {
            hashlib.sha256(archive.read(n)).hexdigest()
            for n in archive.namelist() if n.startswith("word/media/")
        }
    pdf = PdfReader(DOCS / "Informe_Fase2_AndinaRetailCorp.pdf")
    page_text = "\n".join(page.extract_text() or "" for page in pdf.pages)
    figures = re.findall(r"\bFigura\s+(\d+)\.", page_text)
    if figures != [row["figura"] for row in rows]:
        raise ValueError("Las figuras numeradas del PDF difieren del índice del DOCX.")
    if sum(len(page.images) for page in pdf.pages) < len(rows):
        raise ValueError("Faltan imágenes en el PDF exportado.")
    out = [
        "# Control de evidencias",
        "",
        f"Se incorporaron **{len(rows)} capturas reales** al informe DOCX y al PDF. Cada figura contiene título, descripción técnica, interpretación y fuente. El diagrama dimensional de la sección 5 representa las relaciones declaradas en SQL Server.",
        "",
        "| Figura | Captura | Resolución | Resultado mostrado | Estado |",
        "|---:|---|---:|---|---|",
    ]
    for row in rows:
        path = EV / row["archivo"]
        if hashlib.sha256(path.read_bytes()).hexdigest() not in embedded:
            raise ValueError(f"El DOCX carece del archivo {row['archivo']}.")
        with Image.open(path) as picture:
            width, height = picture.size
        uri = path.relative_to(ROOT).as_posix().replace(" ", "%20")
        out.append(
            f"| {row['figura']} | [{path.name}]({uri}) | {width} × {height} | {row['titulo']} | Incorporada |"
        )
    out.extend(("", "## Herramientas de captura", ""))
    for directory, source in CAPTURE_SOURCES.items():
        out.append(f"- [{directory}](08_evidencias/{directory}) · {source}")
    out.extend((
        "", "## Evidencia pendiente y procedimiento", "",
        "| Pantalla pendiente | Paso exacto | Archivo y ubicación en el informe |",
        "|---|---|---|",
        "| Procesamiento de la variante SSIS con transformaciones nativas | Abra un proyecto Integration Services en Visual Studio con SSDT y agregue Andina_Excel_a_DW.dtsx desde 03_etl/ssis. Configure las conexiones. Ejecute con F5 en una instalación compatible y capture Progress o Execution Results. Consulte etl_Bitacora para el CargaID de esa ejecución. | 08_evidencias/03_etl_ssis/009_ejecucion_ssis.png, Anexo 03. |",
        "| Diseñador gráfico del paquete SSIS | Abra el paquete compatible y capture Control Flow y los Data Flow de Clientes, Ventas y Finanzas. Abra el editor de Excel Source de Ventas y muestre hoja, mapeo y conversión. Repita con la variante completa para Derived Column, Conditional Split y Lookup. [Guía con pasos y nombres](03_etl/ssis/README.md) | Archivos 001 a 008 en 08_evidencias/03_etl_ssis, Anexo 03. |",
        "| Grabación de la defensa y enlace | Siga la guía en 10_defensa, grabe la demostración y publique el video con acceso para la docente. Pegue la URL en Cronograma y pruebas finales y vuelva a exportar el PDF. | Enlace en el cuerpo del informe. |",
        "",
        "Para incorporar capturas posteriores, añada a 09_documentacion/catalogo_evidencias.json una entrada con su ruta relativa a 08_evidencias y los campos titulo, tecnica e interpretacion. Para conservar el enlace del video al regenerar, agregue video_url a estado_verificado.json. Ejecute generar_informe.py, Exportar-Informe.ps1 y consolidar_evidencias.py en ese orden.",
    ))
    (ROOT / "CONTROL_EVIDENCIAS.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"{len(rows)} capturas incorporadas y verificadas.")


if __name__ == "__main__":
    main()
