USE DW_AndinaRetailCorp;
GO
-- Ejecutar SOLO después de cargar las tres hojas en dbo.stg_* mediante un importador.
-- Ejecución habitual: el ETL Python y el paquete SSIS llaman directamente al procedimiento.
EXEC dbo.usp_CargarAndina @Origen=N'Staging preparado';
GO
