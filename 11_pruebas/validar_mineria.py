"""Concilia la extracción K-means con Excel y comprueba el modelo serializado."""

from pathlib import Path
import sys

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import silhouette_score

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "06_mineria_datos"))
from segmentacion import CARPETA, VARIABLES, extraer_dw, preparar  # noqa: E402


def validar():
    excel = RAIZ / "01_fuentes" / "datos_andina_retail_corp (2).xlsx"
    ventas = pd.read_excel(excel, sheet_name="Ventas")
    clientes = pd.read_excel(excel, sheet_name="Clientes")
    datos, _, _ = preparar(extraer_dw())
    asignaciones = pd.read_csv(CARPETA / "resultados" / "asignacion_clientes.csv")
    modelo = joblib.load(CARPETA / "modelos" / "segmentacion_kmeans.joblib")

    assert datos["ClienteID"].is_unique and asignaciones["ClienteID"].is_unique
    assert set(clientes["ClienteID"]) == set(datos["ClienteID"]) == set(asignaciones["ClienteID"])
    assert datos["NumeroOrdenes"].sum() == ventas["OrdenID"].nunique()
    assert np.isclose(datos["MontoTotalComprado"].sum(), ventas["Total"].sum(), atol=.01, rtol=0)

    preparados = modelo["imputador"].transform(datos[VARIABLES])
    matriz = modelo["escalador"].transform(preparados)
    grupos = modelo["kmeans"].predict(matriz)
    predichos = [modelo["traduccion_etiqueta"][int(grupo)] for grupo in grupos]
    guardados = datos[["ClienteID"]].merge(asignaciones, on="ClienteID", validate="one_to_one")["Cluster"].tolist()
    assert predichos == guardados
    assert set(asignaciones["NombreCluster"]) == set(modelo["nombres_clusters"].values())

    print(f"PASS  {len(asignaciones)} asignaciones por ClienteID único, conciliadas con Excel y SQL Server.")
    print(f"PASS  {ventas['OrdenID'].nunique()} órdenes y USD {ventas['Total'].sum():,.2f} en la extracción de minería.")
    print("PASS  El modelo serializado reprodujo las 120 asignaciones guardadas.")
    print(f"PASS  Grupos: {asignaciones.groupby('Cluster').size().tolist()}; Silhouette recalculado: {silhouette_score(matriz, grupos):.6f}.")


if __name__ == '__main__':
    validar()
