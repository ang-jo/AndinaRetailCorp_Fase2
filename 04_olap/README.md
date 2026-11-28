# Cubo Andina Retail en SSAS 2022

El cubo multidimensional MOLAP **Andina Retail** se desplegó y procesó en `.SSAS2022` (versión 16.0.42.209), en la base de Analysis Services `OLAP_AndinaRetailCorp`. El origen relacional es `.SQLEXPRESS`, base `DW_AndinaRetailCorp`, mediante autenticación integrada.

## Despliegue y ejecución

Requiere Windows PowerShell 5.1, SQL Server Analysis Services en modo multidimensional, MSOLEDBSQL, las bibliotecas AMO de SSMS y el DW cargado. La cuenta de servicio de SSAS debe tener lectura de las seis dimensiones y tres hechos o vistas indicados en el script. En este equipo la cuenta del servicio es `NT AUTHORITY\NETWORK SERVICE`. En otra instancia use `-CuentaServicioSSAS` con el valor real. Omita `-ConfigurarLectura` si el administrador ya concedió el acceso.

Desde la raíz del proyecto:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\04_olap\modelo_ssas\desplegar_ssas.ps1 -ConfigurarLectura -ExportarXmla .\04_olap\modelo_ssas\AndinaRetail.xmla
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\04_olap\ejecutar_mdx.ps1 -DirectorioSalida .\07_reportes\olap_mdx
```

- `crear_vistas_ssas.sql` expone claves temporales compatibles con los tres granos.
- `AndinaRetail.xmla` se puede abrir en una ventana XMLA de SSMS conectada a Analysis Services. Compruebe la cadena de conexión y los permisos antes de ejecutar.
- Para editar en Visual Studio 2022 con la extensión Analysis Services, use **File → New → Project → Import from Server (Multidimensional and Data Mining)**. Seleccione `.SSAS2022` y `OLAP_AndinaRetailCorp`. Abra *Data Sources*, *Data Source Views*, *Dimensions* y *Cubes*. En las propiedades de despliegue señale la instancia de destino, use **Deploy** y ejecute **Process Full**.
- Para reprocesar tras una carga, en SSMS conéctese al tipo **Analysis Services**, expanda *Databases*, haga clic derecho en `OLAP_AndinaRetailCorp`, elija **Process**, seleccione **Process Full** y pulse **Run**.
- Para consultar, haga clic derecho sobre el catálogo y seleccione **New Query → MDX**. Abra y ejecute los archivos de `consultas_mdx`. El script de PowerShell ejecuta esas mismas consultas mediante ADOMD.NET.

| Grupo | Grano temporal | Roles de negocio |
|---|---|---|
| Ventas | Día | Cliente, Producto, Canal, Vendedor y Región de venta |
| Finanzas | Mes | Tiempo |
| Actividad Web | Año fiscal | Cliente y Región de residencia |

La consulta 09 verifica que el día contiene solo ventas y el mes contiene ventas y finanzas. Las visitas aparecen a nivel anual. La utilidad neta, ROI y márgenes proceden del grupo Finanzas. El catálogo incluye *drill-down*, *roll-up*, *slice*, *dice*, clasificación de clientes, cruce de categoría y segmento y metas.

## Evidencia reproducible

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\04_olap\Capturar-SSAS.ps1
```

El script captura las consolas que leen metadatos del servidor y ejecutan las consultas MDX. Para evidencia del diseñador, en el proyecto importado capture *Data Sources → DW Andina Retail*, la vista *Constelacion Andina*, *Cube Structure* y *Dimension Usage* de *Andina Retail*, y la pestaña *Dimension Structure* de Tiempo, Producto y Cliente. En SSMS capture el diálogo de procesamiento completado y la cuadrícula al ejecutar `02_drill_down_mensual.mdx`, `07_rentabilidad_mensual.mdx` o `09_validar_granularidad.mdx`. Guarde estas capturas adicionales en `08_evidencias/06_olap_ssas`.
