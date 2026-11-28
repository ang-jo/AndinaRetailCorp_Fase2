# Segmentación de clientes 2024

El modelo consume `dbo.vw_MineriaClientes` de `DW_AndinaRetailCorp`. La vista consolida por `ClienteID` las órdenes y la actividad web antes de unirlas al catálogo de clientes activos. El análisis conserva la cobertura de las ventas observadas, del 1 de enero al 20 de diciembre de 2024, y usa actividad web acumulada del año.

## Reproducción

Desde la raíz del proyecto, con el Datawarehouse cargado y las dependencias del proyecto instaladas:

```powershell
python .\06_mineria_datos\segmentacion.py
python -m nbconvert --to notebook --execute --inplace .\06_mineria_datos\segmentacion_kmeans.ipynb --ExecutePreprocessor.timeout=150
python .\08_evidencias\08_kmeans\capturar_jupyter.py
```

El script y el notebook consultan la misma vista. La captura usa Microsoft Edge y el JupyterLab local. Para obtenerla manualmente, ejecute `python -m jupyterlab .\06_mineria_datos`, abra `segmentacion_kmeans.ipynb` y seleccione `Run → Run All Cells`. Capture con `Win+Mayús+S` cada encabezado junto con su celda ejecutada y su resultado, siguiendo los nombres en `08_evidencias/08_kmeans/capturar_jupyter.py`.

## Selección y resultados

Se estandarizaron las cinco variables operativas con `StandardScaler` y se entrenó K-means con semilla 42 y 30 inicializaciones para cada k entre 1 y 10. El codo geométrico señala k=4. El mayor Silhouette fue 0,2197 con k=5 y el grupo menor tuvo 7 clientes, por encima del mínimo analítico del 5 %. Los componentes de PCA explican 63,22 % de la varianza y visualizan el agrupamiento de cinco dimensiones.

La inspección mediante 1,5×IQR señaló un monto, un conteo de órdenes y seis tickets como extremos en sus respectivas variables. Se conservaron los valores que cumplieron los controles. La corrida del proyecto no requirió imputaciones. Para datos posteriores, el script asigna cero a monto y ticket cuando las órdenes son cero, y a tasa cuando las visitas son cero. Los faltantes restantes se imputan con la mediana de cada variable.

| Grupo | Clientes | Observación | Acción para probar |
|---|---:|---|---|
| Compradores de alto valor | 18 | Compra media de USD 10.949,74 y 27,95 % de las ventas observadas. | Probar beneficios de fidelización con grupo de control. |
| Compradores de ticket alto | 7 | Ticket individual medio de USD 1.712,41 con 4,43 órdenes medias. | Probar comunicaciones sobre categorías de alto valor y medir respuesta. |
| Alta conversión web | 31 | Conversión individual media de 13,91 %. | Medir conversión incremental y margen de ofertas digitales. |
| Compradores de actividad media | 43 | Compra media de USD 5.057,60 y conversión individual media de 4,84 %. | Probar venta cruzada y medir frecuencia y ticket. |
| Alta visita web y baja compra | 21 | 299,29 visitas medias por cliente y compra media de USD 2.187,99. | Probar seguimiento digital y medir compras incrementales. |

El agrupamiento es exploratorio. La repetición con semilla 42 conserva las asignaciones. Otras semillas produjeron ARI de 0,57 a 0,78. La omisión de monto produjo ARI de 0,318 y la correlación de monto con frecuencia fue 0,714. Los resultados apoyan el diseño de pruebas comerciales con seguimiento posterior.

## Archivos y relación con Power BI

- `resultados/dataset_analitico.csv` contiene las cinco variables de entrenamiento por cliente.
- `resultados/asignacion_clientes.csv` asigna exactamente un cluster por `ClienteID`. Los identificadores de cluster se ordenan de mayor a menor compra media.
- `resultados/perfil_clusters.csv` contiene medias por cliente, monto acumulado, participación de ventas observadas y acciones por grupo. `TasaConversionWeb` es la media de tasas individuales. El KPI comercial general divide conversiones totales entre visitas totales.
- `resultados/centroides.csv`, `diagnostico_variables.csv`, `metricas_k.csv`, `coordenadas_pca.csv` y `resumen_modelo.json` permiten auditar el ajuste. Los archivos PNG de este directorio son exportaciones directas de Matplotlib. Las capturas reales de JupyterLab se encuentran en `08_evidencias/08_kmeans`.
- `modelos/segmentacion_kmeans.joblib` conserva imputador, escalador, agrupador, PCA, orden de variables y traducción de etiquetas. Para aplicar el modelo, use las versiones registradas en `resumen_modelo.json` y las mismas reglas de ceros estructurales de `preparar`.

En Power BI, relacione las asignaciones por `ClienteID` con una tabla de clientes vigentes o una dimensión puente que tenga una fila por cliente de negocio. Mantenga el detalle de hechos en sus tablas y filtros según su granularidad.
