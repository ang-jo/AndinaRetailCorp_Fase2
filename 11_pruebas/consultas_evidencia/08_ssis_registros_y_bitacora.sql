SET NOCOUNT ON;
SELECT TOP (1) CargaID, Origen, Estado, Extraidos, Cargados, Rechazados, Excluidos, Alertas, DuracionMs
FROM dbo.etl_Bitacora WHERE Origen LIKE N'SSIS%' ORDER BY CargaID DESC;

SELECT N'Ventas' AS Hoja, COUNT(*) AS Staging, (SELECT COUNT(*) FROM dbo.FactVentas) AS Hechos
FROM dbo.stg_Ventas
UNION ALL SELECT N'Clientes',COUNT(*),(SELECT COUNT(*) FROM dbo.FactActividadWeb) FROM dbo.stg_Clientes
UNION ALL SELECT N'Finanzas_Mensual',COUNT(*),(SELECT COUNT(*) FROM dbo.FactFinanzasMensual) FROM dbo.stg_Finanzas;

SELECT Severidad, Motivo, COUNT(*) AS Registros FROM dbo.etl_Errores
WHERE CargaID=(SELECT MAX(CargaID) FROM dbo.etl_Bitacora WHERE Origen LIKE N'SSIS%')
GROUP BY Severidad,Motivo ORDER BY Severidad,Registros DESC;
