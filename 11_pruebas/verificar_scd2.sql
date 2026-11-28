USE DW_AndinaRetailCorp;
GO
SET NOCOUNT ON;
SET XACT_ABORT ON;
DECLARE @Id varchar(10)='CLI-0001', @Original int, @Orders int, @Segmento nvarchar(60),
        @NuevaVigencia datetime2(3), @HistorialAntes int, @Ensayo nvarchar(60);
SELECT @Original=ClienteKey,@Segmento=Segmento,@NuevaVigencia=DATEADD(day,1,
    IIF(VigenciaDesde<SYSUTCDATETIME(), CONVERT(datetime2(3),SYSUTCDATETIME()),VigenciaDesde))
FROM dbo.DimCliente WHERE ClienteID=@Id AND EsActual=1;
IF @Original IS NULL THROW 51700,N'El cliente solicitado no está cargado.',1;
SELECT @Orders=COUNT(*) FROM dbo.FactVentas WHERE ClienteKey=@Original;
SELECT @HistorialAntes=COUNT(*) FROM dbo.DimCliente WHERE ClienteID=@Id;
SET @Ensayo=CONCAT(N'Prueba ',@Original,N' SCD2');
BEGIN TRY
    BEGIN TRANSACTION;
    UPDATE dbo.stg_Clientes SET Segmento=@Ensayo WHERE ClienteID=@Id;
    IF @@ROWCOUNT<>1 THROW 51701,N'No se encontró una única fila del cliente en staging.',1;
    EXEC dbo.usp_CargarAndina @Origen=N'Prueba temporal SCD2', @FechaVigencia=@NuevaVigencia;

    IF NOT EXISTS (SELECT 1 FROM dbo.DimCliente WHERE ClienteKey=@Original AND EsActual=0 AND VigenciaHasta=@NuevaVigencia)
        THROW 51702,N'No cerró la versión original.',1;
    IF NOT EXISTS (SELECT 1 FROM dbo.DimCliente WHERE ClienteID=@Id AND EsActual=1 AND ClienteKey<>@Original
        AND Segmento=@Ensayo AND VigenciaDesde=@NuevaVigencia AND VigenciaHasta IS NULL)
        THROW 51703,N'No abrió una nueva versión vigente.',1;
    IF (SELECT COUNT(*) FROM dbo.FactVentas WHERE ClienteKey=@Original)<>@Orders
        THROW 51704,N'Las órdenes de 2024 cambiaron de versión.',1;
    SELECT ClienteID, ClienteKey, Segmento, EsActual, VigenciaDesde, VigenciaHasta
    FROM dbo.DimCliente WHERE ClienteID=@Id ORDER BY VigenciaDesde;
    SELECT @Orders AS Ordenes2024ConMismaClave, @Original AS ClaveConservada;
    ROLLBACK;
END TRY
BEGIN CATCH
    IF XACT_STATE()<>0 ROLLBACK;
    THROW;
END CATCH;
IF NOT EXISTS (SELECT 1 FROM dbo.DimCliente WHERE ClienteKey=@Original AND EsActual=1 AND Segmento=@Segmento)
    OR (SELECT COUNT(*) FROM dbo.DimCliente WHERE ClienteID=@Id)<>@HistorialAntes
    THROW 51705,N'La prueba no devolvió las filas al estado inicial.',1;
SELECT N'APROBADO' Resultado,N'Cambio de segmento, historia, órdenes y reversión comprobados' Validacion;
GO
