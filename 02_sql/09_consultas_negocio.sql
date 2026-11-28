USE DW_AndinaRetailCorp;
GO
-- Evolución, con contabilidad y muestra transaccional agregadas por separado.
WITH VentaMes AS (
    SELECT DATEFROMPARTS(Anio,Mes,1) AS Periodo,SUM(Total) AS VentasMuestraUSD
    FROM dbo.vw_VentasDetalle GROUP BY Anio,Mes
)
SELECT f.Periodo,f.Ingresos AS IngresosContablesUSD,f.UtilidadNeta,v.VentasMuestraUSD
FROM dbo.vw_FinanzasMes f LEFT JOIN VentaMes v ON v.Periodo=f.Periodo
ORDER BY f.Periodo;

-- Rendimiento por región de venta, canal, categoría, producto, vendedor y segmento.
SELECT N'Región de venta' AS Nivel,RegionVenta AS Grupo,SUM(Total) AS VentasMuestraUSD FROM dbo.vw_VentasDetalle GROUP BY RegionVenta
UNION ALL SELECT N'Canal',Canal,SUM(Total) FROM dbo.vw_VentasDetalle GROUP BY Canal
UNION ALL SELECT N'Categoría',Categoria,SUM(Total) FROM dbo.vw_VentasDetalle GROUP BY Categoria
UNION ALL SELECT N'Producto',NombreProducto,SUM(Total) FROM dbo.vw_VentasDetalle GROUP BY NombreProducto
UNION ALL SELECT N'Vendedor',Vendedor,SUM(Total) FROM dbo.vw_VentasDetalle GROUP BY Vendedor
UNION ALL SELECT N'Segmento',Segmento,SUM(Total) FROM dbo.vw_VentasDetalle GROUP BY Segmento
ORDER BY Nivel,VentasMuestraUSD DESC;

SELECT TOP (10) ClienteID,Segmento,MontoTotalComprado,NumeroOrdenes,TicketPromedio
FROM dbo.vw_MineriaClientes ORDER BY MontoTotalComprado DESC,ClienteID;
GO
