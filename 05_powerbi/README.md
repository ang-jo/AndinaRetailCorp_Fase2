# Power BI Desktop

Abre `Andina Retail Corp.pbip` con una versión reciente de Power BI Desktop. El proyecto contiene un informe PBIR con cuatro páginas y un modelo importado TMSL editable. Las medidas, consultas y tema también están disponibles como `medidas_dax.txt`, `powerquery_m.txt` y `tema_andina.json`.

## Actualizar en otro equipo

1. Ejecuta primero la carga de `DW_AndinaRetailCorp` y la segmentación K-means. Verifica que la carpeta `06_mineria_datos/resultados` contenga `asignacion_clientes.csv` y `perfil_clusters.csv`.
2. En Power BI Desktop, abre **Inicio → Transformar datos → Editar parámetros**. Establece `ServidorSQL` con el nombre de la instancia local que contiene el DW y `CarpetaMineria` con la ruta absoluta a los dos CSV. El valor inicial de servidor es `.\SQLEXPRESS`.
3. Selecciona **Cerrar y aplicar**, luego **Inicio → Actualizar**. Usa autenticación de Windows para el servidor local. Revisa el ámbito y la identidad del servidor si Power BI solicita configurar credenciales o advierte que la instancia local no tiene un certificado válido. Los CSV se leen en UTF-8.
4. Abre la vista **Modelo** y comprueba las líneas 1 a muchos. En **Vista de consultas DAX**, pega `validar_powerbi.dax` y selecciona **Ejecutar**. Contrasta los resultados con `02_sql/08_kpis.sql`. Enero debe mostrar crecimiento en blanco. La actividad web representa todo 2024.

El proyecto se puede reconstruir con el Python estándar de Windows si se requiere cambiar rutas antes de abrir Power BI.

```powershell
python .\05_powerbi\construir_powerbi.py --servidor '.\SQLEXPRESS' --mineria '.\06_mineria_datos\resultados'
```

La conciliación automatizada usa el motor DAX del informe abierto. En la edición MSI de Power BI Desktop, localiza el archivo `msmdsrv.port.txt` bajo `%LOCALAPPDATA%\Microsoft\Power BI Desktop\AnalysisServicesWorkspaces` y usa su puerto con `05_powerbi\validar_motor.ps1 -Puerto <puerto>`. El resultado incluye los valores agregados, los 12 meses, las combinaciones de segmento y categoría y pruebas de aislamiento de filtros.

## Granularidad y filtros

| Página | Filtros principales | Alcance |
|---|---|---|
| Resumen ejecutivo | Mes fiscal | El mes filtra importes contables y ventas de muestra. La conversión web de la tabla de metas conserva el período anual. El cumplimiento de crecimiento requiere un mes y su precedente. |
| Análisis financiero | Mes contable | Ingresos, costos, gastos y rentabilidad provienen de `FactFinanzasMensual`, con 12 registros a nivel de mes. |
| Análisis comercial | Mes, región de venta, canal, segmento y categoría | Las cifras provienen de `FactVentas`. Participación mantiene el universo de canales y conserva los demás filtros. Diciembre abarca ventas de muestra hasta el día 20. |
| Clientes y segmentación | Segmento comercial y grupo K-means | Las visitas y conversiones son acumuladas de 2024. La tabla de perfiles conserva los promedios calculados durante el entrenamiento del grupo completo. |

`DimMes` se deriva de los primeros días de cada mes de `DimTiempo`. Relaciona Finanzas por la clave de mes y filtra Ventas mediante el calendario diario. Los hechos comerciales y web se relacionan por la clave sustituta del cliente. La región de venta y la de residencia son roles distintos. La asignación de minería tiene una fila por `ClienteID` y filtra las versiones de ese cliente desde el perfil de su grupo. Las relaciones activas tienen dirección única desde la dimensión.

**Metas académicas.** Verde indica cumplimiento, ámbar indica una brecha inferior a cinco puntos porcentuales para razones o al 5 % de la meta para importes y rojo identifica brechas iguales o mayores. El flujo se evalúa a USD 37.500 por mes seleccionado. Se usa un intervalo de 40 % a 60 % para cada uno de los dos canales. El crecimiento por segmento y categoría solo es evaluable cuando se identifica una combinación de ambos, un mes y su precedente.

## Evidencias de Power BI

Maximiza Power BI Desktop y usa **Vista → Ajustar a página**. Para tomar una captura directa, ejecuta desde la raíz del proyecto `powershell -NoProfile -ExecutionPolicy Bypass -File .\05_powerbi\capturar_powerbi.ps1 -Nombre 001_importacion_desde_sql.png -Segundos 5` y activa la ventana de Power BI antes de que termine la cuenta. Cambia el nombre para cada pantalla.

| Archivo esperado en `08_evidencias/07_powerbi` | Pantalla que debe prepararse | Sección del informe |
|---|---|---|
| `001_importacion_desde_sql.png` | Power Query. Selecciona `FactFinanzasMensual` con la vista previa, las columnas y los pasos de origen visibles. | 4. Power BI |
| `002_modelo_relaciones.png` | Vista Modelo. Aparta los paneles laterales y muestra el diagrama con tiempo, roles de región y hechos. | 4. Power BI |
| `003_medidas_dax.png` | Vista de consultas DAX con una consulta KPI ejecutada, fórmula o lista de medidas y resultados visibles. | 3. Cálculo de KPIs |
| `004_resumen_ejecutivo.png` | Página Resumen ejecutivo con todos los meses, tarjetas, tendencia y tabla de evaluación. | 6. Tableros |
| `005_analisis_financiero.png` | Página Análisis financiero con todo 2024, estado de resultados, liquidez y crecimiento. | 6. Tableros |
| `006_analisis_comercial.png` | Página Análisis comercial sin selección inicial, con las ventas y la participación por canal. | 6. Tableros |
| `007_clientes_segmentacion.png` | Página Clientes y segmentación, con las tarjetas anuales, grupos K-means y perfiles visibles. | 6. Segmentación |
| `008_filtro_ecommerce.png` | Análisis comercial. Abre Canal y elige E-commerce. Cierra la lista sin quitar la selección y muestra el total actualizado. | 6. Tableros |

## Referencias de implementación

- [Proyectos de Power BI Desktop](https://learn.microsoft.com/power-bi/developer/projects/projects-overview)
- [Estructura PBIR y carpetas del informe](https://learn.microsoft.com/power-bi/developer/projects/projects-report)
- [Definición del modelo semántico](https://learn.microsoft.com/rest/api/fabric/articles/item-management/definitions/semantic-model-definition)
