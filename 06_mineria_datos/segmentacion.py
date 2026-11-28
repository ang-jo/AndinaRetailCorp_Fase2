"""Agrupa clientes de 2024 a partir de la vista analítica de SQL Server."""

import argparse
from contextlib import closing
import json
from pathlib import Path
import sys

import joblib
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import numpy as np
import pandas as pd
import seaborn as sns
import sklearn
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.impute import SimpleImputer
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits


CARPETA = Path(__file__).resolve().parent
sys.path.insert(0, str(CARPETA.parent / "03_etl"))
from etl_andina import conectar  # noqa: E402
from validaciones import resumen_iqr  # noqa: E402

VARIABLES = ["MontoTotalComprado", "NumeroOrdenes", "TicketPromedio", "VisitasWeb", "TasaConversionWeb"]
VISTA = "dbo.vw_MineriaClientes"
SEMILLA = 42
CORRIDAS = 30
COLORES = ["#087e78", "#315f9e", "#a44b68", "#886519", "#69528d", "#596b7a", "#99512f", "#384e62", "#447147", "#947332"]


def extraer_dw():
    columnas = ["ClienteID", "Segmento", *VARIABLES]
    consulta = f"SELECT {', '.join(columnas)} FROM {VISTA} ORDER BY ClienteID;"
    with closing(conectar(autocommit=True)) as conexion:
        filas = conexion.cursor().execute(consulta).fetchall()
    return pd.DataFrame.from_records([tuple(fila) for fila in filas], columns=columnas)


def preparar(datos):
    if datos.empty or datos["ClienteID"].isna().any() or datos["ClienteID"].duplicated().any():
        raise ValueError("La vista debe contener una fila por ClienteID válido")
    valores = datos[VARIABLES].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
    original_nulos = valores.isna().sum()
    valores.loc[valores["NumeroOrdenes"].eq(0), ["MontoTotalComprado", "TicketPromedio"]] = 0.0
    valores.loc[valores["VisitasWeb"].eq(0), "TasaConversionWeb"] = 0.0
    if valores.isna().all().any() or valores.lt(0).any().any() or valores["TasaConversionWeb"].gt(1).any():
        raise ValueError("Se encontraron variables vacías o valores de negocio fuera de rango")
    imputador = SimpleImputer(strategy="median").set_output(transform="pandas")
    completos = imputador.fit_transform(valores)
    diagnostico = pd.DataFrame({
        "Variable": VARIABLES,
        "NulosOrigen": original_nulos.to_list(),
        "ImputacionesMediana": valores.isna().sum().to_list(),
        "AtipicosIQR": [resumen_iqr(completos[col])["registros"] for col in VARIABLES],
        "Minimo": completos.min().to_list(),
        "Mediana": completos.median().to_list(),
        "Maximo": completos.max().to_list(),
    })
    calculo = pd.concat([datos[["ClienteID", "Segmento"]].reset_index(drop=True), completos.reset_index(drop=True)], axis=1)
    return calculo, imputador, diagnostico


def modelo_kmeans(k, semilla=SEMILLA):
    return KMeans(n_clusters=k, n_init=CORRIDAS, random_state=semilla, algorithm="lloyd")


def evaluar(valores):
    escalador = StandardScaler()
    matriz = escalador.fit_transform(valores[VARIABLES])
    if len(np.unique(matriz, axis=0)) < 3:
        raise ValueError("La evaluación exige al menos tres vectores de clientes distintos")
    max_k = min(10, len(matriz) - 1, len(np.unique(matriz, axis=0)))
    filas = []
    modelos = {}
    with threadpool_limits(limits=1):
        for k in range(1, max_k + 1):
            modelo = modelo_kmeans(k).fit(matriz)
            modelos[k] = modelo
            etiquetas = modelo.labels_
            filas.append({"K": k, "Inercia": modelo.inertia_,
                          "Silhouette": silhouette_score(matriz, etiquetas) if k > 1 else np.nan,
                          "GrupoMenor": int(np.bincount(etiquetas).min())})
    metricas = pd.DataFrame(filas)
    x = (metricas["K"] - 1) / (max_k - 1)
    y = (metricas["Inercia"] - metricas["Inercia"].iloc[-1]) / (metricas["Inercia"].iloc[0] - metricas["Inercia"].iloc[-1])
    metricas["DistanciaCodo"] = (1 - x - y) / np.sqrt(2)
    k_codo = int(metricas.loc[metricas["DistanciaCodo"].idxmax(), "K"])
    elegibles = metricas.loc[metricas["Silhouette"].notna() & metricas["GrupoMenor"].ge(max(2, np.ceil(.05 * len(matriz))))]
    if elegibles.empty:
        elegibles = metricas.dropna(subset="Silhouette")
    mejor = elegibles.sort_values(["Silhouette", "K"], ascending=[False, True]).iloc[0]
    k = int(mejor["K"])
    return metricas, k_codo, k, matriz, escalador, modelos[k]


def describir_grupo(centros, cluster):
    z = centros[cluster]
    if z[0] > 0.5 and z[1] > 0.35:
        return "Compradores de alto valor", "Probar beneficios de fidelización y medir compras incrementales frente a un grupo de control."
    if z[4] > 0.5:
        return "Alta conversión web", "Probar ofertas digitales con medición de margen e incremento de conversiones."
    if z[3] > 0.5 and z[0] < -0.35:
        return "Alta visita web y baja compra", "Probar seguimiento digital y medir compras incrementales con un experimento A/B."
    if z[2] > 0.5:
        return "Compradores de ticket alto", "Probar comunicaciones sobre categorías de alto valor y medir respuesta."
    if z[0] < -0.35 and z[1] < -0.25:
        return "Compradores de baja actividad", "Probar una campaña de reactivación con incentivos acotados y medir retorno."
    return "Compradores de actividad media", "Probar venta cruzada y medir cambios en frecuencia y ticket."


def caracterizar(datos, escalador, modelo, matriz):
    orden = np.argsort(-modelo.cluster_centers_[:, 0], kind="stable")
    traduccion = {int(etiqueta): cluster for cluster, etiqueta in enumerate(orden, 1)}
    z = {cluster: modelo.cluster_centers_[etiqueta] for etiqueta, cluster in traduccion.items()}
    datos = datos.copy()
    datos["Cluster"] = pd.Series(modelo.labels_).map(traduccion).to_numpy()
    perfiles = datos.groupby("Cluster", sort=True)[VARIABLES].mean()
    perfiles.insert(0, "Clientes", datos.groupby("Cluster").size())
    nombres = {cluster: describir_grupo(z, cluster)[0] for cluster in perfiles.index}
    repetidos = {nombre for nombre in nombres.values() if list(nombres.values()).count(nombre) > 1}
    nombres = {cluster: f"{nombre} (grupo {cluster})" if nombre in repetidos else nombre
               for cluster, nombre in nombres.items()}
    perfiles.insert(0, "NombreCluster", perfiles.index.map(nombres))
    perfiles["Recomendacion"] = [describir_grupo(z, cluster)[1] for cluster in perfiles.index]
    perfiles["MontoAcumuladoUSD"] = datos.groupby("Cluster")["MontoTotalComprado"].sum()
    monto_total = perfiles["MontoAcumuladoUSD"].sum()
    perfiles["ParticipacionEnVentas"] = perfiles["MontoAcumuladoUSD"] / monto_total if monto_total else 0.0
    datos["NombreCluster"] = datos["Cluster"].map(nombres)
    pca = PCA(n_components=2, svd_solver="full").fit(matriz)
    datos[["PC1", "PC2"]] = pca.transform(matriz)
    inversa = escalador.inverse_transform(modelo.cluster_centers_[orden])
    centroides = pd.DataFrame(inversa, index=perfiles.index, columns=VARIABLES)
    centroides.insert(0, "NombreCluster", perfiles["NombreCluster"])
    return datos, perfiles, centroides, pca, traduccion, nombres


def sensibilidad(datos, matriz, modelo, k):
    with threadpool_limits(limits=1):
        repeticion = modelo_kmeans(k).fit_predict(matriz)
        sin_monto = StandardScaler().fit_transform(datos[[v for v in VARIABLES if v != "MontoTotalComprado"]])
        alterno = modelo_kmeans(k).fit_predict(sin_monto)
        return {
            "mismo_resultado_misma_semilla": bool(np.array_equal(modelo.labels_, repeticion)),
            "ari_semillas_alternativas": {str(seed): float(adjusted_rand_score(
                modelo.labels_, modelo_kmeans(k, seed).fit_predict(matriz))) for seed in (7, 19, 77)},
            "ari_sin_monto": float(adjusted_rand_score(modelo.labels_, alterno)),
            "correlacion_monto_ordenes": float(datos["MontoTotalComprado"].corr(datos["NumeroOrdenes"])),
        }


def graficos(metricas, k_codo, k, datos, perfiles, pca):
    sns.set_theme(style="whitegrid", font_scale=1.00, rc={"axes.spines.top": False, "axes.spines.right": False})
    figura, eje = plt.subplots(figsize=(8.0, 3.1), layout="constrained")
    eje.plot(metricas["K"], metricas["Inercia"], linewidth=2.3, marker="o", color=COLORES[0])
    eje.axvline(k_codo, color=COLORES[2], linestyle="--", label=f"Codo geométrico: k={k_codo}")
    eje.set(title="Método del codo", xlabel="Número de grupos (k)", ylabel="Inercia", xticks=metricas["K"])
    eje.legend(loc="upper right", frameon=False)
    yield "metodo_del_codo", figura

    figura, eje = plt.subplots(figsize=(8.0, 3.1), layout="constrained")
    utilizables = metricas.dropna(subset=["Silhouette"])
    colores = [COLORES[0] if grupo == k else "#aabbd2" for grupo in utilizables["K"]]
    barras = eje.bar(utilizables["K"], utilizables["Silhouette"], color=colores)
    eje.bar_label(barras, fmt="%.3f", fontsize=9, padding=4)
    eje.set(title=f"Coeficiente Silhouette | k seleccionado = {k}", xlabel="Número de grupos (k)",
            ylabel="Silhouette medio", xticks=utilizables["K"], ylim=(0, utilizables["Silhouette"].max() * 1.24))
    yield "coeficiente_silhouette", figura

    figura, eje = plt.subplots(figsize=(8.0, 3.6), layout="constrained")
    for cluster, filas in datos.groupby("Cluster", sort=True):
        nombre = filas["NombreCluster"].iloc[0]
        eje.scatter(filas["PC1"], filas["PC2"], c=COLORES[cluster - 1], s=38, alpha=.8,
                    edgecolors="white", linewidths=.35, label=f"{cluster}. {nombre}")
    varianza = pca.explained_variance_ratio_
    eje.set(title=f"Distribución de los {len(datos)} clientes mediante PCA",
            xlabel=f"Componente 1 ({varianza[0]:.1%} de varianza)",
            ylabel=f"Componente 2 ({varianza[1]:.1%})")
    eje.legend(loc="upper left", bbox_to_anchor=(1.01, 1), fontsize=8, frameon=False)
    yield "dispersion_pca", figura

    figura, eje = plt.subplots(figsize=(8.0, 3.2), layout="constrained")
    tasas = perfiles["Clientes"] / len(datos)
    barras = eje.barh(perfiles["NombreCluster"], tasas, color=COLORES[:len(perfiles)])
    eje.bar_label(barras, labels=[f"{n} ({tasa:.1%})" for n, tasa in zip(perfiles["Clientes"], tasas)], padding=5)
    eje.set(title="Distribución de clientes por grupo", xlabel="Participación de clientes", xlim=(0, tasas.max() * 1.37))
    eje.xaxis.set_major_formatter(PercentFormatter(1))
    eje.invert_yaxis()
    yield "distribucion_clusters", figura


def ejecutar(salida=CARPETA / "resultados", ruta_modelo=CARPETA / "modelos" / "segmentacion_kmeans.joblib"):
    datos, imputador, diagnostico = preparar(extraer_dw())
    metricas, k_codo, k, matriz, escalador, modelo = evaluar(datos)
    datos, perfiles, centroides, pca, traduccion, nombres = caracterizar(datos, escalador, modelo, matriz)
    verificacion = sensibilidad(datos, matriz, modelo, k)
    resumen = {"origen_sql": VISTA, "clientes": len(datos), "variables": VARIABLES, "semilla": SEMILLA,
               "inicializaciones_por_k": CORRIDAS, "k_codo": k_codo, "k_elegido": k,
               "metodo_seleccion": "Mayor Silhouette entre candidatos con cada grupo ≥5 % de clientes (mínimo dos).",
               "silhouette": float(metricas.loc[metricas["K"].eq(k), "Silhouette"].iloc[0]),
               "inercia_final": float(modelo.inertia_), "varianza_pca": pca.explained_variance_ratio_.tolist(),
               "versiones": {"python": sys.version.split()[0], "numpy": np.__version__, "pandas": pd.__version__,
                             "scikit_learn": sklearn.__version__}, "reproducibilidad": verificacion}
    salida.mkdir(parents=True, exist_ok=True)
    ruta_modelo.parent.mkdir(parents=True, exist_ok=True)
    tablas = {"dataset_analitico": datos[["ClienteID", "Segmento", *VARIABLES]],
              "asignacion_clientes": datos[["ClienteID", "Cluster", "NombreCluster"]],
              "diagnostico_variables": diagnostico, "metricas_k": metricas,
              "perfil_clusters": perfiles.reset_index(), "centroides": centroides.reset_index(),
              "coordenadas_pca": datos[["ClienteID", "Cluster", "PC1", "PC2"]]}
    for nombre, tabla in tablas.items():
        tabla.to_csv(salida / f"{nombre}.csv", index=False, encoding="utf-8", float_format="%.12g")
    for nombre, figura in graficos(metricas, k_codo, k, datos, perfiles, pca):
        figura.savefig(salida / f"{nombre}.png", dpi=220, facecolor="white")
        plt.close(figura)
    joblib.dump({"imputador": imputador, "escalador": escalador, "kmeans": modelo, "pca": pca,
                 "variables": VARIABLES, "traduccion_etiqueta": traduccion, "nombres_clusters": nombres,
                 "versiones": resumen["versiones"], "semilla": SEMILLA}, ruta_modelo, compress=3)
    (salida / "resumen_modelo.json").write_text(json.dumps(resumen, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return resumen, diagnostico, metricas, perfiles, centroides


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--salida", type=Path, default=CARPETA / "resultados")
    parser.add_argument("--modelo", type=Path, default=CARPETA / "modelos" / "segmentacion_kmeans.joblib")
    args = parser.parse_args()
    resumen, diagnostico, metricas, perfiles, _ = ejecutar(args.salida, args.modelo)
    print(json.dumps(resumen, indent=2, ensure_ascii=False))
    print("\nPreparación de datos\n", diagnostico.to_string(index=False))
    print("\nMétricas evaluadas\n", metricas.round(4).to_string(index=False))
    print("\nDistribución\n", perfiles[["NombreCluster", "Clientes", "MontoTotalComprado", "NumeroOrdenes",
          "TicketPromedio", "VisitasWeb", "TasaConversionWeb"]].round(4).to_string())


if __name__ == "__main__":
    main()
