USE DW_AndinaRetailCorp;
GO
CREATE OR ALTER VIEW dbo.vw_VentasDetalle AS
SELECT v.VentaKey,v.OrdenID,t.Fecha,t.Anio,t.Semestre,t.Trimestre,t.Mes,t.NombreMes,c.ClienteID,c.Segmento,
       c.RegionResidencia,p.NombreProducto,p.Categoria,ca.NombreCanal AS Canal,e.NombreEquipo AS Vendedor,
       r.NombreRegion AS RegionVenta,v.Cantidad,v.PrecioUnitario,v.Total,v.FlagCalidad
FROM dbo.FactVentas v JOIN dbo.DimTiempo t ON t.TiempoKey=v.TiempoKey
JOIN dbo.DimCliente c ON c.ClienteKey=v.ClienteKey JOIN dbo.DimProducto p ON p.ProductoKey=v.ProductoKey
JOIN dbo.DimCanal ca ON ca.CanalKey=v.CanalKey JOIN dbo.DimVendedor e ON e.VendedorKey=v.VendedorKey
JOIN dbo.DimRegion r ON r.RegionKey=v.RegionKey;
GO
CREATE OR ALTER VIEW dbo.vw_FinanzasMes AS
SELECT t.Fecha AS Periodo,t.Anio,t.Mes,t.NombreMes,f.Ingresos,f.CostoVentas,f.GastosOperativos,f.UtilidadNeta,
       f.FlujoCaja,f.InversionesRealizadas,f.RetornoInversion
FROM dbo.FactFinanzasMensual f JOIN dbo.DimTiempo t ON t.TiempoKey=f.TiempoKey;
GO
CREATE OR ALTER VIEW dbo.vw_MineriaClientes AS
WITH Ventas AS (
    SELECT c.ClienteID,SUM(f.Total) AS MontoTotal,COUNT(DISTINCT f.OrdenID) AS Ordenes
    FROM dbo.FactVentas f JOIN dbo.DimCliente c ON c.ClienteKey=f.ClienteKey GROUP BY c.ClienteID
), Web AS (
    SELECT c.ClienteID,SUM(CONVERT(bigint,w.VisitasWeb)) AS Visitas,SUM(CONVERT(bigint,w.ConversionesWeb)) AS Conversiones
    FROM dbo.FactActividadWeb w JOIN dbo.DimCliente c ON c.ClienteKey=w.ClienteKey GROUP BY c.ClienteID
)
SELECT c.ClienteID,c.Segmento,CAST(COALESCE(v.MontoTotal,0) AS decimal(18,2)) AS MontoTotalComprado,
       COALESCE(v.Ordenes,0) AS NumeroOrdenes,CAST(COALESCE(v.MontoTotal/NULLIF(v.Ordenes,0),0) AS decimal(18,6)) AS TicketPromedio,
       w.Visitas AS VisitasWeb,w.Conversiones AS ConversionesWeb,
       CAST(1.0*w.Conversiones/NULLIF(w.Visitas,0) AS decimal(18,10)) AS TasaConversionWeb
FROM dbo.DimCliente c LEFT JOIN Ventas v ON v.ClienteID=c.ClienteID
LEFT JOIN Web w ON w.ClienteID=c.ClienteID WHERE c.EsActual=1;
GO
