SET NOCOUNT ON;
SELECT COUNT(*) AS Relaciones,
       SUM(CONVERT(int,is_disabled)) AS Inactivas,
       SUM(CONVERT(int,is_not_trusted)) AS NoVerificadas
FROM sys.foreign_keys
WHERE OBJECT_NAME(parent_object_id) LIKE 'Fact%' OR OBJECT_NAME(parent_object_id) LIKE 'Dim%';
DBCC CHECKCONSTRAINTS WITH ALL_CONSTRAINTS;
SELECT CargaID, Estado, Extraidos, Cargados, Rechazados, Excluidos, Alertas, DuracionMs
FROM dbo.etl_Bitacora WHERE CargaID IN (
    SELECT TOP (2) CargaID FROM dbo.etl_Bitacora WHERE Origen LIKE 'Python%' ORDER BY CargaID DESC
) ORDER BY CargaID;
