SET NOCOUNT ON;
SELECT Canal,SUM(Total) AS USD,
       CAST(100.0*SUM(Total)/NULLIF(SUM(SUM(Total)) OVER (),0) AS decimal(12,2)) AS [11 Participacion %]
FROM dbo.vw_VentasDetalle GROUP BY Canal ORDER BY USD DESC;

SELECT COALESCE(Segmento,N'Todos') AS Segmento,
       COALESCE(Categoria,N'Todas') AS Categoria,
       SUM(Total) AS [12 Ventas USD]
FROM dbo.vw_VentasDetalle
GROUP BY GROUPING SETS ((Segmento),(Categoria),(Segmento,Categoria))
ORDER BY GROUPING(Segmento)+GROUPING(Categoria) DESC, [12 Ventas USD] DESC;
