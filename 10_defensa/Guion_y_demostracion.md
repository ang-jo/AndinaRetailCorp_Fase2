# Defensa de Andina Retail Corp · Fase 2

Universidad Don Bosco · Datawarehouse y Minería de Datos (DMD941) · Ciclo 02-2026 · Ing. Katherine Vigil

Usar `Defensa_Andina_Retail_Corp_Fase_2.pptx` y alternar entre las diapositivas y las aplicaciones indicadas. La guía oficial pide un PDF único y el enlace a un video que demuestre el funcionamiento. La evaluación oral virtual se anunciará en el foro del curso. Los tiempos y responsables son una distribución sugerida para el equipo.

## Guion y distribución sugerida · 12 minutos

| Tiempo | Integrante | Láminas | Exposición y demostración |
|---|---|---|---|
| 0:00–1:45 | José Francisco Cortéz Montano (CM252750) | 1–3 | Presenta la necesidad de integrar finanzas y ventas. Abre el Excel original en solo lectura, muestra las hojas y explica las 850 órdenes, los 12 meses contables y los 120 clientes con actividad web anual. |
| 1:45–4:15 | José Ángel García Gómez (GG253638) | 4–6 | Explica la constelación, los granos y SCD 2. Ejecuta SSIS y muestra bitácora, conteos e integridad en SQL Server. Explica las 3 exclusiones y 113 órdenes conservadas con bandera. |
| 4:15–6:30 | Eduardo Ernesto Henríquez Cañas (HH132104) | 7–11 | Ejecuta SQL de KPIs, presenta noviembre y octubre y diferencia las dos fuentes. Abre Analysis Services, muestra el cubo y ejecuta una consulta MDX de ventas mensuales. |
| 6:30–8:45 | Eduardo Alejandro Sosa Valadares (SV251407) | 12–13 | Abre Power BI Desktop, navega las cuatro páginas, aplica E-commerce y contrasta el resultado con SQL. Muestra en enero el crecimiento en blanco y explica el alcance anual de actividad web. |
| 8:45–12:00 | Julio Fernando Ruiz Ramos (RR252692) | 14–18 | Ejecuta el notebook, explica codo, Silhouette, grupos y limitaciones. Concluye con hipótesis comerciales y conciliación de ambos importes contra Excel. |

## Demostración paso a paso

Ejecutar los comandos desde la raíz `AndinaRetailCorp_Fase2`. Ensayar con una copia de trabajo si se cambiarán parámetros o configuraciones de origen.

1. **Excel.** Abrir `01_fuentes/datos_andina_retail_corp (2).xlsx`. Recorrer Contexto, Ventas, Clientes y Finanzas_Mensual. En Finanzas_Mensual señalar filas 14 y 15 vacías y la nota de la fila 16. En Clientes diferenciar `ClienteID` y `Nombre`.
2. **ETL.** Mostrar el Control Flow y la extracción de las tres hojas en Visual Studio con la extensión SSIS, o las evidencias del paquete si el diseñador local requiere instalación. En el equipo de la prueba, ejecutar el paquete con la versión 17 de DTExec. Verificar `DTSER_SUCCESS (0)` y mostrar dónde quedan auditoría y alertas.

   ```powershell
   $dtexecAndina = 'C:\Program Files\Microsoft SQL Server\170\DTS\Binn\DTExec.exe'
   & $dtexecAndina /F '.\03_etl\ssis\Andina_Excel_a_DW.dtsx' /Reporting V
   ```

   El paquete usa el origen configurado al construirlo. Para trasladarlo, ejecutar `Construir-Paquete.ps1` con Windows PowerShell 5.1 de 64 bits, el parámetro `-Excel` con la ruta del libro y `-Servidor` con la instancia destino. El DTExec 16 local tenía la evaluación vencida. La ejecución exitosa usó DTExec 17.0.1000.7. Para reproducir la carga como ruta independiente usar `python .\03_etl\etl_andina.py`.

3. **SQL Server.** Abrir `DW_AndinaRetailCorp` en SSMS mediante `.\SQLEXPRESS` y autenticación de Windows. Ejecutar `02_sql/07_validaciones.sql` y `02_sql/08_kpis.sql`. Mostrar 850, 12 y 120 en las tres tablas de hechos. Mostrar que las tasas usan divisiones de sumas y que enero carece de período anterior. Contrastar USD 705.113,80 de ventas, USD 2.331.474,57 de ingresos y cero diferencias con el Excel.
4. **SSAS.** Conectar a Analysis Services en `.\SSAS2022`, abrir `OLAP_AndinaRetailCorp` y el cubo `Andina Retail Corp`. Mostrar dimensiones, grupos y estado de procesamiento. Ejecutar `04_olap/consultas_mdx/02_drill_down_mensual.mdx`, seguido de `09_validar_granularidad.mdx` si hay tiempo. Alternativa ejecutable desde Windows PowerShell 5.1:

   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\04_olap\ejecutar_mdx.ps1 -Consulta '02*'
   ```

5. **Power BI.** Abrir `05_powerbi/Andina Retail Corp.pbip` en Desktop y revisar parámetros `ServidorSQL` y `CarpetaMineria` si cambia el equipo. Mostrar la página ejecutiva, financiera, comercial y de clientes. Seleccionar E-commerce en Comercial y contrastar USD 310.238,22 de ventas. En la vista DAX, ejecutar `05_powerbi/validar_powerbi.dax` para comprobar que ese filtro no rebaja el total contable. En enero, mostrar los dos crecimientos sin dato y el alcance anual de visitas web.
6. **K-means.** Abrir `06_mineria_datos/segmentacion_kmeans.ipynb` en JupyterLab y ejecutar todas las celdas. Enfatizar que el codo apuntó a cuatro y la métrica Silhouette favoreció cinco bajo el mínimo del 5 % de clientes por grupo. Revisar los 120 registros y presentar una acción comercial por uno o dos grupos. Los grupos se solapan y se usan como una hipótesis para experimentos.
7. **Cierre.** Retomar el PDF, mostrar la matriz de cumplimiento y la trazabilidad por evidencia. Concluir con los resultados reproducibles y las limitaciones de representatividad.

## Guion para grabar el video

- **Apertura, 20 segundos.** Presentar el curso, el proyecto y los integrantes. Mostrar la portada y el título del caso.
- **Fuente, 60 segundos.** Mostrar el Excel, la cobertura de la muestra y el grano de cada hoja. Acercar las celdas relevantes antes de cambiar de ventana.
- **Carga e integridad, 2 minutos.** Grabar la salida de DTExec, la bitácora y las consultas de conteo. Registrar en pantalla el código de salida y los totales esperados.
- **KPIs y OLAP, 2 minutos.** Ejecutar la consulta SQL, mostrar el cubo y abrir el resultado MDX. Explicar dos valores y el grano del filtro.
- **Tableros, 2 minutos.** Navegar entre las páginas, activar y limpiar un filtro. Mostrar con DAX o con una página separada por qué los ingresos contables conservan su contexto.
- **Segmentación, 2 minutos.** Mostrar la ejecución del notebook, ambas métricas y el tamaño de grupos. Cerrar con una hipótesis y una forma de validarla.
- **Cierre, 40 segundos.** Mostrar conciliación, evidencias y limitaciones. La voz de cada integrante debe acompañar el segmento que presenta.

Grabar a 1080p con interfaz ampliada para que se lean consultas y resultados. Revisar que el audio, el cursor y los cambios de aplicación se entiendan. Publicar en un destino autorizado por el equipo y comprobar la reproducción con permisos de una persona externa al archivo.

**Enlace al video publicado** · ______________________________________

## Preguntas probables y respuestas técnicas

**¿Por qué difieren ventas e ingresos?** FactVentas representa 850 órdenes de una muestra y suma USD 705.113,80. FactFinanzasMensual representa estados contables mensuales y suma USD 2.331.474,57. La cobertura de la muestra equivale al 30,24 % del total contable. Cada cifra concilia con su hoja.

**¿Por qué separar las tablas de hechos?** Las ventas tienen grano por orden, Finanzas por mes y web por cliente anual. Unirlas directamente multiplicaría los importes repetidos. Las dimensiones proporcionan contexto compartido donde es compatible.

**¿Cómo se preserva el histórico de clientes?** Un cambio de atributos cierra la vigencia de la versión anterior y crea una nueva clave sustituta vigente. Las filas de hechos conservan la clave ya asignada al repetirse la misma carga.

**¿Por qué se mantuvieron órdenes con alertas y clientes de nombre idéntico?** Las ventas identificadas cumplen las reglas de importes e integridad. Se conservan con marca para su investigación. `ClienteID` distingue identidades de negocio y permite conservar los nombres repetidos.

**¿Qué sucede al ejecutar el ETL otra vez?** Las claves de orden, mes y cliente-año preservan la granularidad. Los controles vuelven a realizarse y se crea una nueva entrada de bitácora. Las dos cargas Python consecutivas conciliaron las mismas 850 ventas y 12 meses contables.

**¿Por qué se calcula el ROI con sumas?** El ROI anual divide la utilidad anual entre la inversión anual. Promediar porcentajes mensuales daría a meses de inversión diferente el mismo peso.

**¿Por qué enero queda en blanco y diciembre requiere cautela?** La serie comienza en 2024 y carece de diciembre de 2023 para comparar enero. Diciembre 2024 tiene el mes contable completo y ventas de muestra únicamente hasta el día 20.

**¿Qué aporta el cubo frente al informe interactivo?** SSAS procesa el modelo multidimensional y permite explorar jerarquías con MDX. Power BI facilita el acceso de gerencia a indicadores y filtros a partir de su modelo semántico.

**¿Cómo se eligió k=5?** Se evaluaron k de 1 a 10 con StandardScaler e inicializaciones reproducibles. El codo señaló cuatro. Cinco alcanzó el mayor Silhouette elegible, 0,2197, con 7 clientes en el grupo menor. El valor y la sensibilidad indican separación débil.

**¿Cómo se validó que el cluster no duplica ventas en Power BI?** La asignación tiene 120 claves `ClienteID` únicas. La propagación parte del perfil y usa las relaciones de cliente del modelo. El motor DAX mantiene 850 órdenes y USD 705.113,80 en el contexto general.

**¿Podemos atribuir una compra a una visita web?** La fuente web informa visitas y conversiones totales por cliente. Sirve para describir comportamiento anual y plantear experimentos. El dataset carece de eventos con fecha y vínculo a una orden individual.

## Checklist de ensayo y entrega

- [ ] Abrir en el equipo de grabación Excel, SSMS, Power BI y JupyterLab antes de grabar.
- [ ] Confirmar la conexión al DW, Analysis Services y la ruta de CSV de segmentación.
- [ ] Confirmar que DTExec 17 está operativo y que el paquete apunta al Excel correcto.
- [ ] Revisar conteos, bitácora y 12 KPIs en la salida visible de la carga seleccionada.
- [ ] Ejecutar al menos una consulta MDX y comprobar el grano de sus resultados.
- [ ] Verificar que la segmentación usa 120 asignaciones únicas y muestra k=5.
- [ ] Ensayar transiciones y participación de las cinco personas.
- [ ] Revisar la legibilidad de todas las figuras en el PDF y los pies de evidencia.
- [ ] Grabar, publicar y comprobar que la docente pueda abrir el video.
- [ ] Sustituir el espacio reservado por el enlace probado y entregar el PDF por Aula Digital según la guía.
