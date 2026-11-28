"""Captura la interfaz real de JupyterLab mostrando un notebook ya ejecutado."""

from contextlib import closing
import json
from math import ceil
import os
from pathlib import Path
from secrets import token_urlsafe
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from urllib.error import URLError
from urllib.request import urlopen

from playwright.sync_api import sync_playwright


SALIDA = Path(__file__).resolve().parent
NOTEBOOK = SALIDA.parents[1] / "06_mineria_datos" / "segmentacion_kmeans.ipynb"
CAPTURAS = {
    "Andina Retail Corp | Segmentación de clientes 2024": "001_ejecucion_notebook.png",
    "Preparación y verificación de variables": "002_preparacion_datos.png",
    "Método del codo": "003_metodo_del_codo.png",
    "Coeficiente Silhouette y selección de k": "004_coeficiente_silhouette.png",
    "Distribución de clientes | Proyección PCA": "005_distribucion_pca.png",
    "Tamaño e interpretación de los grupos": "006_distribucion_clusters.png",
    "Resultados del entrenamiento": "007_resultados_entrenamiento.png",
    "Verificación del modelo serializado": "../09_pruebas_finales/008_prueba_reproducibilidad_kmeans.png",
}


def verificar_notebook(path):
    contenido = json.loads(path.read_text(encoding="utf-8"))
    celdas = [celda for celda in contenido["cells"] if celda["cell_type"] == "code"]
    if not celdas or any(celda["execution_count"] is None or any(
            s["output_type"] == "error" for s in celda["outputs"]) for celda in celdas):
        raise ValueError("Ejecute todas las celdas de segmentacion_kmeans.ipynb antes de capturar.")


def esperar_servidor(url, proceso):
    limite = monotonic() + 60
    while monotonic() < limite and proceso.poll() is None:
        try:
            with urlopen(url, timeout=2) as respuesta:
                if respuesta.status == 200:
                    return
        except (URLError, TimeoutError):
            sleep(0.5)
    raise RuntimeError("JupyterLab no respondió dentro del intervalo de espera.")


def capturar(base, token):
    with sync_playwright() as playwright:
        navegador = playwright.chromium.launch(channel="msedge", headless=True)
        pagina = navegador.new_page(viewport={"width": 1220, "height": 874}, device_scale_factor=1,
                                   locale="es-SV")
        pagina.goto(f"{base}/lab/tree/{NOTEBOOK.name}?token={token}", wait_until="domcontentloaded")
        notebook = pagina.locator(".jp-Notebook").first
        notebook.wait_for(state="visible", timeout=90000)
        lateral = pagina.locator(".jp-SideBar .lm-TabBar-tab.lm-mod-current").first
        if lateral.count() and pagina.locator("#jp-left-stack").is_visible():
            lateral.click()
        for titulo, nombre in CAPTURAS.items():
            encabezado = notebook.get_by_role("heading", name=titulo, exact=True)
            encabezado.wait_for(state="attached", timeout=90000)
            encabezado.evaluate("element => element.scrollIntoView({block: 'start', behavior: 'instant'})")
            siguiente = encabezado.locator(
                "xpath=ancestor::*[contains(concat(' ', normalize-space(@class), ' '), ' jp-Cell ')][1]"
                "/following-sibling::*[contains(concat(' ', normalize-space(@class), ' '), ' jp-CodeCell ')][1]"
            )
            salida = siguiente.locator(".jp-OutputArea").first
            salida.wait_for(state="visible", timeout=15000)
            pagina.evaluate("document.fonts.ready")
            rectangulo = salida.bounding_box()
            alto = min(pagina.viewport_size["height"], ceil(rectangulo["y"] + rectangulo["height"] + 19))
            destino = (SALIDA / nombre).resolve()
            destino.parent.mkdir(parents=True, exist_ok=True)
            pagina.screenshot(path=str(destino), animations="disabled",
                              clip={"x": 0, "y": 0, "width": pagina.viewport_size["width"], "height": alto})
            print(nombre)
        navegador.close()


def main():
    verificar_notebook(NOTEBOOK)
    with closing(socket.socket()) as puerto_disponible:
        puerto_disponible.bind(("127.0.0.1", 0))
        puerto = puerto_disponible.getsockname()[1]
    token = token_urlsafe(32)
    base = f"http://127.0.0.1:{puerto}"
    with TemporaryDirectory(prefix="andina_jupyter_", ignore_cleanup_errors=True) as temporal:
        temporal = Path(temporal)
        configuracion = temporal / "user-settings" / "@jupyterlab" / "notebook-extension"
        configuracion.mkdir(parents=True)
        (configuracion / "tracker.jupyterlab-settings").write_text(
            '{"windowingMode":"none","codeCellConfig":{"lineWrap":true}}', encoding="utf-8")
        noticias = temporal / "user-settings" / "@jupyterlab" / "apputils-extension"
        noticias.mkdir(parents=True)
        (noticias / "notification.jupyterlab-settings").write_text(
            '{"fetchNews":"false","checkForUpdates":false}', encoding="utf-8")
        entorno = dict(os.environ, JUPYTERLAB_SETTINGS_DIR=str(temporal / "user-settings"),
                      JUPYTER_RUNTIME_DIR=str(temporal / "runtime"))
        proceso = subprocess.Popen([sys.executable, "-m", "jupyterlab", "--no-browser",
            "--ServerApp.ip=127.0.0.1", f"--ServerApp.port={puerto}", "--ServerApp.port_retries=0",
            "--ServerApp.terminals_enabled=False", f"--ServerApp.root_dir={NOTEBOOK.parent}",
            f"--IdentityProvider.token={token}"], stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT, env=entorno,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        try:
            esperar_servidor(f"{base}/api/status?token={token}", proceso)
            capturar(base, token)
        finally:
            proceso.terminate()
            proceso.wait(timeout=15)


if __name__ == "__main__":
    main()
