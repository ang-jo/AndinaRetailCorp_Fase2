# Andina Retail Corp · Fase 2

Implementación de DMD941, Universidad Don Bosco, ciclo 02-2026. El proyecto integra el ejercicio 2024 en SQL Server 2022. Ventas, finanzas y actividad web se consultan por orden, mes y cliente-año, respectivamente.

El informe editable y el PDF para Aula Digital están en [09_documentacion](09_documentacion). El [control de evidencias](CONTROL_EVIDENCIAS.md) vincula cada captura con su figura. El enlace de defensa se agrega al informe después de que el equipo grabe y publique el video.

## Preparación

- SQL Server 2022, sqlcmd, SSMS y ODBC Driver 18 con autenticación integrada. Instancia probada: .\SQLEXPRESS.
- Windows PowerShell 5.1 de 64 bits, proveedores Microsoft.ACE.OLEDB.16.0 y MSOLEDBSQL, y un runtime SSIS con licencia vigente. El paquete compatible se ejecutó con DTExec 17.0.1000.7. La variante de transformaciones nativas requiere SSDT o la edición indicada en la guía de SSIS.
- Analysis Services 2022 en modo multidimensional, bibliotecas AMO de SSMS y permisos de lectura para el servicio. Instancia probada: .\SSAS2022.
- Power BI Desktop y Python 3.13. Microsoft Word exporta el informe en Windows.

El Excel y los PDF de referencia están en [01_fuentes](01_fuentes). Sus huellas se registran en 01_fuentes/SHA256SUMS.txt. Para cambiar el origen, establezca las variables de .env.example en la sesión de PowerShell.

## Reproducción desde la raíz

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\02_sql\instalar_dw.ps1 -Servidor '.\SQLEXPRESS'
```

Para la carga primaria, siga [la guía del paquete SSIS](03_etl/ssis). Para una recarga independiente, ejecute Python. Las dos rutas usan las mismas reglas SQL y conservan el historial de cliente.

```powershell
.\.venv\Scripts\python.exe .\03_etl\etl_andina.py
sqlcmd -S '.\SQLEXPRESS' -E -C -b -f 65001 -i .\02_sql\07_validaciones.sql
sqlcmd -S '.\SQLEXPRESS' -E -C -b -f 65001 -i .\02_sql\08_kpis.sql
.\.venv\Scripts\python.exe .\06_mineria_datos\segmentacion.py
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\04_olap\modelo_ssas\desplegar_ssas.ps1 -ConfigurarLectura
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\04_olap\ejecutar_mdx.ps1 -DirectorioSalida .\07_reportes\olap_mdx
```

La opción ConfigurarLectura concede lectura a la cuenta de servicio de SSAS. En otro equipo ajuste ServidorSSAS, ServidorSQL y CuentaServicioSSAS, u omita la opción si el servicio ya tiene ese acceso.

Abra Andina Retail Corp.pbip en Power BI Desktop. Si cambió la ubicación o el servidor, revise ServidorSQL y CarpetaMineria en **Transformar datos → Editar parámetros**. Seleccione **Actualizar** con autenticación de Windows. [Guía del modelo y las capturas](05_powerbi/README.md)

## Pruebas, regeneración y defensa

```powershell
.\.venv\Scripts\python.exe .\11_pruebas\conciliar_fuente.py
.\.venv\Scripts\python.exe .\11_pruebas\validar_conciliacion.py
sqlcmd -S '.\SQLEXPRESS' -E -C -b -f 65001 -i .\11_pruebas\verificar_scd2.sql
.\.venv\Scripts\python.exe .\09_documentacion\generar_informe.py
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\09_documentacion\Exportar-Informe.ps1
.\.venv\Scripts\python.exe .\09_documentacion\consolidar_evidencias.py
```

La prueba integrada lee el Datawarehouse y compara el Excel conciliado, los resultados del motor DAX, los CSV de ADOMD.NET y la asignación del modelo. Para regenerar la prueba DAX en otra sesión, siga el README de Power BI. Ejecute la prueba SCD2 en una sesión sin otra carga simultánea. La transacción verifica el cierre y la apertura de versiones y devuelve los datos al estado inicial.

El diagrama dimensional y los resultados agregados están en [07_reportes](07_reportes). Los registros de ejecución están en [03_etl/logs](03_etl/logs). La [matriz de cumplimiento](11_pruebas/MATRIZ_CUMPLIMIENTO.md) identifica los alcances verificados y pendientes. El [material de defensa](10_defensa) contiene la presentación y la guía del equipo.
