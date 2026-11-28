USE DW_AndinaRetailCorp;
GO
SET NOCOUNT ON;
SELECT name AS BaseDatos, compatibility_level AS Compatibilidad, create_date AS Creada
FROM sys.databases WHERE database_id=DB_ID();

SELECT s.name AS Esquema, t.name AS Tabla, etiq.Tipo
FROM sys.tables t JOIN sys.schemas s ON s.schema_id=t.schema_id
CROSS APPLY (VALUES(CASE WHEN t.name LIKE 'Dim%' THEN N'Dimensión'
                         WHEN t.name LIKE 'Fact%' THEN N'Hecho'
                         WHEN t.name LIKE 'stg[_]%' THEN N'Staging'
                         ELSE N'Control' END)) etiq(Tipo)
WHERE s.name=N'dbo' AND (t.name LIKE 'Dim%' OR t.name LIKE 'Fact%' OR t.name LIKE 'stg[_]%' OR t.name LIKE 'etl[_]%')
ORDER BY etiq.Tipo,t.name;

SELECT OBJECT_NAME(fk.parent_object_id) AS TablaOrigen, pc.name AS Clave,
       OBJECT_NAME(fk.referenced_object_id) AS TablaReferenciada,
       CONVERT(bit, 1 - fk.is_disabled) AS Activa, CONVERT(bit, 1 - fk.is_not_trusted) AS Verificada
FROM sys.foreign_keys fk JOIN sys.foreign_key_columns fc ON fc.constraint_object_id=fk.object_id
JOIN sys.columns pc ON pc.object_id=fc.parent_object_id AND pc.column_id=fc.parent_column_id
ORDER BY TablaOrigen,Clave;

;WITH Conteo AS (
SELECT 'DimTiempo' AS Tabla, 366 AS Esperado, COUNT(*) AS Actual FROM dbo.DimTiempo UNION ALL
SELECT 'DimCliente (actual)',120,COUNT(*) FROM dbo.DimCliente WHERE EsActual=1 UNION ALL
SELECT 'DimProducto',20,COUNT(*) FROM dbo.DimProducto UNION ALL
SELECT 'DimCanal',2,COUNT(*) FROM dbo.DimCanal UNION ALL
SELECT 'DimVendedor',5,COUNT(*) FROM dbo.DimVendedor UNION ALL
SELECT 'DimRegion',4,COUNT(*) FROM dbo.DimRegion UNION ALL
SELECT 'FactVentas',850,COUNT(*) FROM dbo.FactVentas UNION ALL
SELECT 'FactFinanzasMensual',12,COUNT(*) FROM dbo.FactFinanzasMensual UNION ALL
SELECT 'FactActividadWeb',120,COUNT(*) FROM dbo.FactActividadWeb)
SELECT *, Actual-Esperado AS Diferencia FROM Conteo;

SELECT 'Ventas' AS Hoja, COUNT(*) AS Staging, (SELECT COUNT(*) FROM dbo.FactVentas) AS Hechos
FROM dbo.stg_Ventas
UNION ALL SELECT 'Clientes',COUNT(*),(SELECT COUNT(*) FROM dbo.FactActividadWeb) FROM dbo.stg_Clientes
UNION ALL SELECT 'Finanzas_Mensual',COUNT(*),(SELECT COUNT(*) FROM dbo.FactFinanzasMensual) FROM dbo.stg_Finanzas;

SELECT N'Ventas transaccionales' AS Concepto,
       (SELECT SUM(TRY_CONVERT(decimal(14,2), Total)) FROM dbo.stg_Ventas) AS Staging,
       (SELECT SUM(Total) FROM dbo.FactVentas) AS Hechos
UNION ALL SELECT N'Ingresos contables',
       (SELECT SUM(TRY_CONVERT(decimal(14,2), Ingresos)) FROM dbo.stg_Finanzas),
       (SELECT SUM(Ingresos) FROM dbo.FactFinanzasMensual)
UNION ALL SELECT N'Utilidad neta',
       (SELECT SUM(TRY_CONVERT(decimal(14,2), UtilidadNeta)) FROM dbo.stg_Finanzas),
       (SELECT SUM(UtilidadNeta) FROM dbo.FactFinanzasMensual);

SELECT N'Ventas con claves huérfanas' AS Prueba, COUNT_BIG(*) AS Incidencias
FROM dbo.FactVentas f
LEFT JOIN dbo.DimTiempo t ON f.TiempoKey=t.TiempoKey LEFT JOIN dbo.DimCliente c ON f.ClienteKey=c.ClienteKey
LEFT JOIN dbo.DimProducto p ON f.ProductoKey=p.ProductoKey LEFT JOIN dbo.DimCanal ca ON f.CanalKey=ca.CanalKey
LEFT JOIN dbo.DimVendedor v ON f.VendedorKey=v.VendedorKey LEFT JOIN dbo.DimRegion r ON f.RegionKey=r.RegionKey
WHERE t.TiempoKey IS NULL OR c.ClienteKey IS NULL OR p.ProductoKey IS NULL OR ca.CanalKey IS NULL
   OR v.VendedorKey IS NULL OR r.RegionKey IS NULL
UNION ALL SELECT N'Finanzas con clave huérfana',COUNT_BIG(*) FROM dbo.FactFinanzasMensual f
LEFT JOIN dbo.DimTiempo t ON f.TiempoKey=t.TiempoKey WHERE t.TiempoKey IS NULL
UNION ALL SELECT N'Actividad web con claves huérfanas',COUNT_BIG(*) FROM dbo.FactActividadWeb f
LEFT JOIN dbo.DimTiempo t ON f.TiempoKey=t.TiempoKey LEFT JOIN dbo.DimCliente c ON f.ClienteKey=c.ClienteKey
LEFT JOIN dbo.DimRegion r ON f.RegionKey=r.RegionKey
WHERE t.TiempoKey IS NULL OR c.ClienteKey IS NULL OR r.RegionKey IS NULL
UNION ALL SELECT N'Residencias con clave huérfana',COUNT_BIG(*) FROM dbo.DimCliente c
LEFT JOIN dbo.DimRegion r ON c.RegionResidenciaKey=r.RegionKey WHERE r.RegionKey IS NULL
UNION ALL SELECT N'Órdenes duplicadas',COUNT_BIG(*)-COUNT_BIG(DISTINCT OrdenID) FROM dbo.FactVentas
UNION ALL SELECT N'Meses contables duplicados',COUNT_BIG(*)-COUNT_BIG(DISTINCT TiempoKey) FROM dbo.FactFinanzasMensual
UNION ALL SELECT N'Clientes anuales duplicados',COUNT_BIG(*)-COUNT_BIG(DISTINCT c.ClienteID)
FROM dbo.FactActividadWeb f JOIN dbo.DimCliente c ON f.ClienteKey=c.ClienteKey
UNION ALL SELECT N'Reglas de importes o cantidades incumplidas',COUNT_BIG(*) FROM dbo.FactVentas
WHERE ABS(Total-Cantidad*PrecioUnitario)>0.02 OR Cantidad NOT BETWEEN 1 AND 5 OR PrecioUnitario<=0
UNION ALL SELECT N'Reglas de utilidad o ROI incumplidas',COUNT_BIG(*) FROM dbo.FactFinanzasMensual
WHERE ABS(UtilidadNeta-(Ingresos-CostoVentas-GastosOperativos))>0.02
   OR ABS(RetornoInversion-UtilidadNeta/NULLIF(InversionesRealizadas,0))>0.0001
UNION ALL SELECT N'Conversiones ajenas al rango permitido',COUNT_BIG(*) FROM dbo.FactActividadWeb
WHERE ConversionesWeb NOT BETWEEN 0 AND VisitasWeb;

DBCC CHECKCONSTRAINTS WITH ALL_CONSTRAINTS;
SELECT TOP (8) CargaID, Origen, InicioUTC, FinUTC, DuracionMs, Estado, Extraidos, Cargados, Rechazados, Excluidos, Alertas
FROM dbo.etl_Bitacora ORDER BY CargaID DESC;
SELECT Hoja,Severidad,Motivo,COUNT(*) AS Filas FROM dbo.etl_Errores
WHERE CargaID=(SELECT MAX(CargaID) FROM dbo.etl_Bitacora)
GROUP BY Hoja,Severidad,Motivo ORDER BY Severidad,Hoja;
GO
