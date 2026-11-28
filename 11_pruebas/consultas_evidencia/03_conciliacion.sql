SET NOCOUNT ON;
SELECT 'DimTiempo' AS Tabla, COUNT(*) AS Cargados FROM dbo.DimTiempo
UNION ALL SELECT 'DimCliente (vigente)', COUNT(*) FROM dbo.DimCliente WHERE EsActual=1
UNION ALL SELECT 'DimProducto', COUNT(*) FROM dbo.DimProducto
UNION ALL SELECT 'DimCanal', COUNT(*) FROM dbo.DimCanal
UNION ALL SELECT 'DimVendedor', COUNT(*) FROM dbo.DimVendedor
UNION ALL SELECT 'DimRegion', COUNT(*) FROM dbo.DimRegion
UNION ALL SELECT 'FactVentas', COUNT(*) FROM dbo.FactVentas
UNION ALL SELECT 'FactFinanzasMensual', COUNT(*) FROM dbo.FactFinanzasMensual
UNION ALL SELECT 'FactActividadWeb', COUNT(*) FROM dbo.FactActividadWeb;

SELECT 'Ventas transaccionales' AS Concepto, SUM(Total) AS TotalUSD FROM dbo.FactVentas
UNION ALL SELECT 'Ingresos contables', SUM(Ingresos) FROM dbo.FactFinanzasMensual
UNION ALL SELECT 'Utilidad neta', SUM(UtilidadNeta) FROM dbo.FactFinanzasMensual;
