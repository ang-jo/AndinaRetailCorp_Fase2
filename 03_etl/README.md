# Extracción y perfilado con Python

El ejecutable abre el Excel en solo lectura y registra su SHA-256. Conserva el número de fila de origen al cargar staging. SQL Server valida, transforma y carga la constelación a través de los procedimientos del proyecto. SSIS dispone de su propio flujo de extracción en `ssis/`.

```powershell
python .\03_etl\etl_andina.py --solo-perfil
python .\03_etl\etl_andina.py
```

El primer comando genera el perfil del Excel sin conexión. La carga utiliza la instancia `.\SQLEXPRESS`, autenticación integrada y ODBC Driver 18 por defecto. Configure `ANDINA_SQL_SERVER` si cambia la instancia o `ANDINA_ODBC_CONNECTION` si necesita una cadena ODBC diferente. Los scripts de creación de SQL Server deben estar aplicados antes de cargar.

| Salida | Contenido |
|---|---|
| `logs/calidad_antes_etl.json` | Tipos observados, faltantes, duplicados, estadísticas, valores atípicos, distribuciones, validaciones y conciliación anual y mensual entre fuentes. |
| `logs/calidad_despues_etl.json` | Conteos de destino, comparación con Fase 1, relaciones huérfanas, alertas de negocios y diferencias monetarias con el Excel. |
| `logs/carga_sql_*.json` | Inicio, fin, duración, SHA-256 y resumen SQL de cada ejecución. Los motivos de exclusión, rechazo y alerta se consultan en `dbo.etl_Errores` y `dbo.etl_Bitacora`. |

La carga Python prepara staging, copia las tres hojas y carga hechos y dimensiones en una sola transacción SQL. En caso de error revierte esa transacción y registra el error mediante `dbo.usp_RegistrarFallo`. El perfil antes y después queda disponible como JSON para su revisión o automatización.
