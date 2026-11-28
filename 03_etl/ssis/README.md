# Carga de Excel con SSIS

Los dos paquetes se generaron mediante el modelo de objetos oficial de SSIS 2022. Usan autenticación integrada, el proveedor ACE de 64 bits para Excel y un destino OLE DB para `DW_AndinaRetailCorp`.

| Paquete | Componentes y resultado local |
|---|---|
| `Andina_Excel_a_DW_compatible.dtsx` | Excel Source y Data Conversion hacia OLE DB Destination para cada hoja. Los Execute SQL Tasks preparan staging, aplican las reglas y búsquedas de claves en T-SQL, cargan dimensiones y hechos y revisan conciliación y llaves foráneas. Ejecutado con DTExec 17.0.1000.7 y código 0. |
| `Andina_Excel_a_DW.dtsx` | Añade Derived Column para normalizar ClienteID, Lookup para verificar su presencia en staging y Conditional Split para identificar blancos y la nota de Finanzas. Ambas ramas conservan las filas en staging para permitir el registro de rechazos y exclusiones. Generado mediante SSIS 2022. DTExec 17 detuvo la ejecución por la edición de Integration Services (0xC000F427). |

DTExec 16.0.1000.6 devolvió 0xC0000033 por período de evaluación expirado. Se verificó la variante compatible desde el runtime 17 disponible sin cambiar el motor relacional SQL Server 2022.

## Reproducir la carga

1. Desde la raíz del proyecto aplica el esquema con `& ".\02_sql\instalar_dw.ps1" -Servidor ".\SQLEXPRESS"`.
2. Si cambió el equipo o la ruta del Excel, genera de nuevo los archivos con **Windows PowerShell 5.1 de 64 bits**. La generación conecta al Excel y al DW para obtener metadatos de campos y destinos.

   ```powershell
   $libro = (Get-ChildItem ".\01_fuentes" -Filter "*.xlsx" | Select-Object -First 1).FullName
   powershell.exe -NoProfile -File ".\03_etl\ssis\Construir-Paquete.ps1" -Excel $libro -Servidor ".\SQLEXPRESS" -Compatibilidad
   powershell.exe -NoProfile -File ".\03_etl\ssis\Construir-Paquete.ps1" -Excel $libro -Servidor ".\SQLEXPRESS"
   ```

3. Ejecuta la variante compatible con el runtime verificado. Para la variante completa usa el diseñador de SSDT o un runtime SSIS que incluya los componentes, según el mensaje de la edición instalada.

   ```powershell
   & "C:\Program Files\Microsoft SQL Server\170\DTS\Binn\DTExec.exe" /F ".\03_etl\ssis\Andina_Excel_a_DW_compatible.dtsx" /REP EWI |
       Tee-Object -FilePath ".\03_etl\logs\ssis_reproduccion.log"
   $LASTEXITCODE
   sqlcmd -S ".\SQLEXPRESS" -E -d DW_AndinaRetailCorp -b -f 65001 -i ".\11_pruebas\consultas_evidencia\08_ssis_registros_y_bitacora.sql"
   ```

4. Comprueba 120 clientes, 850 ventas y 15 filas financieras escritas en staging. La bitácora debe registrar 985 filas extraídas, 982 cargadas, cero rechazos, tres exclusiones y 113 órdenes con alerta. Los registros cargados incluyen 850 líneas de venta, 12 meses contables y 120 acumulados web. Hay 112 alertas por ventas físicas del equipo E-commerce y tres por compras previas a la fecha de alta. Dos órdenes tienen ambos motivos.

SSIS registra los identificadores naturales que entrega el proveedor de Excel. La ubicación física en el libro se conserva con el extractor Python, que también registra `FilaOrigen`.

## Capturas desde Visual Studio

El diseñador de paquetes requiere la extensión oficial **SQL Server Integration Services Projects** en Visual Studio. En el equipo de ejecución se verificó el runtime de línea de comandos. Para completar las tomas del diseñador, abre Visual Studio 2022 en un equipo con la extensión y aplica estos pasos.

1. Crea un **Integration Services Project**, selecciona **SQL Server 2022** en **Project → Properties → Configuration Properties → General → TargetServerVersion**. En **SSIS Packages**, elige **Add Existing Package → File System** y selecciona el paquete.
2. Captura **Control Flow** mostrando las tareas 01 a 06 y sus flechas. Guarda `08_evidencias/03_etl_ssis/001_control_flow.png`. Pie sugerido **Flujo de control SSIS**. Explica el orden de carga y la conciliación.
3. Abre **03 Ventas a staging** y captura **Data Flow**, con origen, conversión y destino. En la variante completa muestra además el Derived Column, el Lookup y las dos ramas. Guarda `002_data_flow_ventas.png`. Abre **04 Finanzas a staging** para capturar el Conditional Split y sus ramas. Guarda `003_data_flow_finanzas.png`.
4. Abre **Excel Source → Connection Manager**, muestra la hoja y el mapeo de columnas. Captura `004_configuracion_origen_excel.png`. Abre **OLE DB Destination → Mappings** y captura `005_configuracion_mapeo_ole_db.png`.
5. En la variante completa, abre las configuraciones de **Derived Column**, **Lookup → Columns** y **Conditional Split**, captura las expresiones y los mapeos como `006_transformacion_cliente.png`, `007_lookup_cliente.png` y `008_conditional_split_finanzas.png`. El Lookup de SSIS comprueba presencia del ClienteID en staging. El procedimiento SQL determina la versión dimensional válida según la fecha del hecho.
6. Ejecuta el paquete con **Start Debugging**. Si finaliza bien, captura **Progress/Execution Results**, incluyendo el mensaje de éxito y las filas enviadas a OLE DB. Guarda `009_ejecucion_ssis.png`. En SSMS ejecuta `11_pruebas/consultas_evidencia/08_ssis_registros_y_bitacora.sql` y captura los tres resultados como `010_registros_y_bitacora_ssis.png`.
7. Incorpora 001 a 009 en la sección del informe dedicada a la implementación ETL. Integra 010 junto a las conciliaciones después de la carga. Indica en cada figura cuál variante se ejecutó. Usa la fuente «Elaboración propia».

## Inspeccionar el paquete y la ejecución desde PowerShell

`inspeccionar_ssis.ps1` lee el paquete XML serializado por SSIS y los logs originales de DTExec. Úsalo para revisar la configuración sin el diseñador y documenta las salidas como inspecciones de consola.

```powershell
& ".\03_etl\ssis\inspeccionar_ssis.ps1" -Vista Control -Variante Compatible
& ".\03_etl\ssis\inspeccionar_ssis.ps1" -Vista Conexiones -Variante Completo
& ".\03_etl\ssis\inspeccionar_ssis.ps1" -Vista Datos -Variante Completo -Flujo Ventas
& ".\03_etl\ssis\inspeccionar_ssis.ps1" -Vista Datos -Variante Completo -Flujo Finanzas
& ".\03_etl\ssis\inspeccionar_ssis.ps1" -Vista Ejecucion
```

[Documentación de Microsoft sobre ejecución con DTExec](https://learn.microsoft.com/sql/integration-services/packages/dtexec-utility)

[Extensión SQL Server Integration Services Projects](https://marketplace.visualstudio.com/items?itemName=SSIS.SqlServerIntegrationServicesProjects)
