USE DW_AndinaRetailCorp;
GO
SET NOCOUNT ON;
-- KPI 1–5. Las unidades monetarias son USD. Los porcentajes se muestran en puntos porcentuales.
SELECT SUM(Ingresos) AS IngresosUSD, SUM(UtilidadNeta) AS UtilidadUSD,
       CAST(100.0*(SUM(Ingresos)-SUM(CostoVentas))/NULLIF(SUM(Ingresos),0) AS decimal(12,4)) AS [01 Margen bruto %],
       CAST(100.0*SUM(UtilidadNeta)/NULLIF(SUM(Ingresos),0) AS decimal(12,4)) AS [02 Margen neto %],
       CAST(100.0*SUM(UtilidadNeta)/NULLIF(SUM(InversionesRealizadas),0) AS decimal(12,4)) AS [03 ROI %],
       SUM(FlujoCaja) AS [04 Flujo de caja USD],
       CAST(100.0*SUM(GastosOperativos)/NULLIF(SUM(Ingresos),0) AS decimal(12,4)) AS [05 Gastos operativos %]
FROM dbo.FactFinanzasMensual;

-- KPI 6. Comparación con el mes calendario inmediato, sin rellenar períodos ausentes.
SELECT a.Periodo, a.Ingresos AS IngresosUSD, p.Ingresos AS IngresosMesAnteriorUSD,
       CAST(100.0*(a.Ingresos-p.Ingresos)/NULLIF(p.Ingresos,0) AS decimal(12,4)) AS [06 Crecimiento ingresos %]
FROM dbo.vw_FinanzasMes a LEFT JOIN dbo.vw_FinanzasMes p ON p.Periodo=DATEADD(month,-1,a.Periodo)
ORDER BY a.Periodo;

-- KPI 7–9. Actividad web es un acumulado anual; el denominador comercial cuenta ClienteID.
WITH Web AS (
    SELECT SUM(CONVERT(bigint,VisitasWeb)) AS Visitas, SUM(CONVERT(bigint,ConversionesWeb)) AS Conversiones
    FROM dbo.FactActividadWeb
), Ventas AS (
    SELECT SUM(v.Total) AS VentasUSD, COUNT(DISTINCT v.OrdenID) AS Ordenes,
           COUNT(DISTINCT c.ClienteID) AS Compradores
    FROM dbo.FactVentas v JOIN dbo.DimCliente c ON c.ClienteKey=v.ClienteKey
)
SELECT Visitas,Conversiones,CAST(100.0*Conversiones/NULLIF(Visitas,0) AS decimal(12,4)) AS [07 Conversión web %],
       Compradores,Ordenes,VentasUSD,
       CAST(VentasUSD/NULLIF(Compradores,0) AS decimal(14,2)) AS [08 Ventas por cliente USD],
       CAST(VentasUSD/NULLIF(Ordenes,0) AS decimal(14,2)) AS [09 Ticket promedio USD]
FROM Web CROSS JOIN Ventas;

-- KPI 10. Mes y trimestre, con detalle individual y combinado de canal y región.
WITH Periodos AS (
    SELECT p.Tipo,p.Periodo, v.Canal,v.RegionVenta,v.Total
    FROM dbo.vw_VentasDetalle v
    CROSS APPLY (VALUES
        ('Mes', DATEFROMPARTS(v.Anio,v.Mes,1)),
        ('Trimestre',DATEFROMPARTS(v.Anio,1+3*(v.Trimestre-1),1))
    ) p(Tipo,Periodo)
), Resumen AS (
    SELECT Tipo,Periodo,Canal,RegionVenta,SUM(Total) AS VentasUSD
    FROM Periodos
    GROUP BY GROUPING SETS ((Tipo,Periodo),(Tipo,Periodo,Canal),(Tipo,Periodo,RegionVenta),
                            (Tipo,Periodo,Canal,RegionVenta))
)
SELECT a.Tipo,a.Periodo,COALESCE(a.Canal,N'Todos') AS Canal,COALESCE(a.RegionVenta,N'Todas') AS RegionVenta,
       a.VentasUSD,p.VentasUSD AS VentasPeriodoAnteriorUSD,
       CAST(100.0*(a.VentasUSD-p.VentasUSD)/NULLIF(p.VentasUSD,0) AS decimal(12,4)) AS [10 Crecimiento ventas %]
FROM Resumen a LEFT JOIN Resumen p ON p.Tipo=a.Tipo
    AND p.Periodo=DATEADD(month,CASE a.Tipo WHEN 'Mes' THEN -1 ELSE -3 END,a.Periodo)
    AND (p.Canal=a.Canal OR (p.Canal IS NULL AND a.Canal IS NULL))
    AND (p.RegionVenta=a.RegionVenta OR (p.RegionVenta IS NULL AND a.RegionVenta IS NULL))
ORDER BY a.Tipo,a.Periodo,a.Canal,a.RegionVenta;

-- KPI 11. Denominador común de todos los canales dentro del período.
WITH PorCanal AS (SELECT Canal,SUM(Total) AS VentasUSD FROM dbo.vw_VentasDetalle GROUP BY Canal)
SELECT Canal,VentasUSD,CAST(100.0*VentasUSD/NULLIF(SUM(VentasUSD) OVER(),0) AS decimal(12,4)) AS [11 Participación canal %]
FROM PorCanal ORDER BY VentasUSD DESC;

-- KPI 12. Los subtotales se distinguen explícitamente de los cruces.
SELECT COALESCE(Segmento,N'Todos') AS Segmento, COALESCE(Categoria,N'Todas') AS Categoria,
       CASE WHEN GROUPING(Segmento)=1 THEN N'Categoría'
            WHEN GROUPING(Categoria)=1 THEN N'Segmento' ELSE N'Cruce' END AS Nivel,
       SUM(Total) AS [12 Ventas USD]
FROM dbo.vw_VentasDetalle
GROUP BY GROUPING SETS ((Segmento),(Categoria),(Segmento,Categoria))
ORDER BY Nivel,[12 Ventas USD] DESC;
GO
