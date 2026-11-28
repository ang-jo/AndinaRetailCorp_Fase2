SET NOCOUNT ON;
WITH Web AS (
    SELECT SUM(VisitasWeb) AS Visitas, SUM(ConversionesWeb) AS Conversiones FROM dbo.FactActividadWeb
), Ventas AS (
    SELECT SUM(Total) AS Monto, COUNT(DISTINCT ClienteID) AS Clientes, COUNT(DISTINCT OrdenID) AS Ordenes
    FROM dbo.vw_VentasDetalle
)
SELECT Visitas, Conversiones, CAST(100.0*Conversiones/NULLIF(Visitas,0) AS decimal(12,2)) AS [07 Conversion %],
       Clientes, Ordenes, CAST(Monto/NULLIF(Clientes,0) AS decimal(14,2)) AS [08 Ventas/cliente USD],
       CAST(Monto/NULLIF(Ordenes,0) AS decimal(14,2)) AS [09 Ticket USD]
FROM Web CROSS JOIN Ventas;

WITH Meses AS (SELECT DATEFROMPARTS(Anio,Mes,1) AS Periodo,SUM(Total) AS Ventas
               FROM dbo.vw_VentasDetalle GROUP BY Anio,Mes)
SELECT a.Periodo, a.Ventas, CAST(100.0*(a.Ventas-p.Ventas)/NULLIF(p.Ventas,0) AS decimal(12,2)) AS [10 Crecimiento ventas %]
FROM Meses a LEFT JOIN Meses p ON p.Periodo=DATEADD(month,-1,a.Periodo) ORDER BY a.Periodo;
