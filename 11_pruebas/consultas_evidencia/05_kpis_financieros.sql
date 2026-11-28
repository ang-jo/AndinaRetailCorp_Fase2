SET NOCOUNT ON;
WITH Totales AS (
    SELECT SUM(Ingresos) AS I, SUM(CostoVentas) AS C, SUM(UtilidadNeta) AS U,
           SUM(InversionesRealizadas) AS Inv, SUM(FlujoCaja) AS F, SUM(GastosOperativos) AS G
    FROM dbo.FactFinanzasMensual
)
SELECT KPI, Resultado, Unidad FROM Totales
CROSS APPLY (VALUES (N'01 Margen bruto',100.0*(I-C)/NULLIF(I,0),N'%'),
  (N'02 Margen neto',100.0*U/NULLIF(I,0),N'%'),(N'03 ROI',100.0*U/NULLIF(Inv,0),N'%'),
  (N'04 Flujo de caja',F,N'USD'),(N'05 Gastos operativos',100.0*G/NULLIF(I,0),N'%')) r(KPI,Valor,Unidad)
CROSS APPLY (SELECT CAST(Valor AS decimal(14,2))) n(Resultado);

SELECT a.Periodo, a.Ingresos, CAST(100.0*(a.Ingresos-p.Ingresos)/NULLIF(p.Ingresos,0) AS decimal(12,2))
       AS [06 Crecimiento ingresos %]
FROM dbo.vw_FinanzasMes a LEFT JOIN dbo.vw_FinanzasMes p ON p.Periodo=DATEADD(month,-1,a.Periodo)
ORDER BY a.Periodo;
