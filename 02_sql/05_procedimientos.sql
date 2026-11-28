USE DW_AndinaRetailCorp;
GO
SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
GO
CREATE OR ALTER PROCEDURE dbo.usp_PrepararCarga @Origen nvarchar(256)=N'Excel'
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @Estado int;
    EXEC @Estado=sys.sp_getapplock @Resource=N'AndinaRetail:staging',
        @LockMode='Exclusive', @LockOwner='Session', @LockTimeout=30000;
    IF @Estado < 0 THROW 51001, N'No se obtuvo el bloqueo de carga.', 1;

    DECLARE @Inicio nvarchar(30)=CONVERT(nvarchar(30), SYSUTCDATETIME(), 126);
    EXEC sys.sp_set_session_context N'AndinaInicio', @Inicio;
    DELETE dbo.stg_Ventas;
    DELETE dbo.stg_Clientes;
    DELETE dbo.stg_Finanzas;
END;
GO
CREATE OR ALTER PROCEDURE dbo.usp_RegistrarFallo
    @Origen nvarchar(256), @Mensaje nvarchar(2048)
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @Inicio datetime2(3)=COALESCE(
        TRY_CONVERT(datetime2(3), SESSION_CONTEXT(N'AndinaInicio')), SYSUTCDATETIME());
    INSERT dbo.etl_Bitacora (Origen, InicioUTC, FinUTC, Estado, Extraidos, Cargados, Rechazados, Excluidos, Alertas, Mensaje)
    VALUES (@Origen, @Inicio, SYSUTCDATETIME(), 'FALLIDO', 0, 0, 0, 0, 0, @Mensaje);
    EXEC sys.sp_set_session_context N'AndinaInicio', NULL;
    IF APPLOCK_MODE(N'public', N'AndinaRetail:staging', 'Session') = 'Exclusive'
        EXEC sys.sp_releaseapplock @Resource=N'AndinaRetail:staging', @LockOwner='Session';
END;
GO
CREATE OR ALTER PROCEDURE dbo.usp_CargarAndina
    @Origen nvarchar(256)=N'Excel', @FechaVigencia datetime2(3)=NULL
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    SET ANSI_PADDING ON;
    SET ANSI_WARNINGS ON;
    SET ARITHABORT ON;
    SET CONCAT_NULL_YIELDS_NULL ON;
    SET NUMERIC_ROUNDABORT OFF;
    SET @FechaVigencia=COALESCE(@FechaVigencia, SYSUTCDATETIME());
    DECLARE @Inicio datetime2(3)=COALESCE(
        TRY_CONVERT(datetime2(3), SESSION_CONTEXT(N'AndinaInicio')), SYSUTCDATETIME());
    DECLARE @TransaccionPropia bit=IIF(@@TRANCOUNT=0,1,0), @Bloqueo int;
    DECLARE @FechaCierre date='20241231';

    BEGIN TRY
        IF @TransaccionPropia=1 BEGIN TRANSACTION;
        EXEC @Bloqueo=sys.sp_getapplock @Resource=N'AndinaRetail:carga',
             @LockMode='Exclusive', @LockOwner='Transaction', @LockTimeout=30000;
        IF @Bloqueo < 0 THROW 51002, N'No se obtuvo el bloqueo de actualización del DW.', 1;

        IF NOT EXISTS (SELECT 1 FROM dbo.stg_Ventas)
           OR NOT EXISTS (SELECT 1 FROM dbo.stg_Clientes)
           OR NOT EXISTS (SELECT 1 FROM dbo.stg_Finanzas)
            THROW 51003, N'Las tres hojas deben estar presentes en staging.', 1;

        DECLARE @Meses TABLE (Mes tinyint PRIMARY KEY, Nombre nvarchar(12) COLLATE DATABASE_DEFAULT);
        INSERT @Meses VALUES (1,N'Enero'),(2,N'Febrero'),(3,N'Marzo'),(4,N'Abril'),(5,N'Mayo'),(6,N'Junio'),
                             (7,N'Julio'),(8,N'Agosto'),(9,N'Septiembre'),(10,N'Octubre'),(11,N'Noviembre'),(12,N'Diciembre');
        ;WITH Calendario AS (
            SELECT CONVERT(date,'20240101') AS Fecha
            UNION ALL SELECT DATEADD(day,1,Fecha) FROM Calendario WHERE Fecha < @FechaCierre
        )
        INSERT dbo.DimTiempo (TiempoKey, Fecha, Dia, DiaSemana, Mes, NombreMes, Trimestre, Semestre, Anio)
        SELECT CONVERT(int,CONVERT(char(8),cal.Fecha,112)), cal.Fecha, DAY(cal.Fecha),
               CHOOSE(1 + DATEDIFF(day,CONVERT(date,'19000101'),cal.Fecha)%7,
                   N'Lunes',N'Martes',N'Miércoles',N'Jueves',N'Viernes',N'Sábado',N'Domingo'),
               MONTH(cal.Fecha), mes.Nombre, DATEPART(quarter,cal.Fecha), (MONTH(cal.Fecha)+5)/6, YEAR(cal.Fecha)
        FROM Calendario cal JOIN @Meses mes ON mes.Mes=MONTH(cal.Fecha)
        WHERE NOT EXISTS (SELECT 1 FROM dbo.DimTiempo dt WHERE dt.Fecha=cal.Fecha)
        OPTION (MAXRECURSION 366);

        ;WITH Entrada AS (
            SELECT FilaOrigen, UPPER(TRIM(ClienteID)) AS ClienteID, NULLIF(TRIM(Nombre),N'') AS Nombre,
                   NULLIF(TRIM(Segmento),N'') AS Segmento, NULLIF(TRIM(Region),N'') AS Region,
                   TRY_CONVERT(date,NULLIF(TRIM(FechaRegistro),N''),23) AS FechaRegistro,
                   TRY_CONVERT(int,NULLIF(TRIM(VisitasWeb2024),N'')) AS VisitasWeb,
                   TRY_CONVERT(int,NULLIF(TRIM(ConversionesWeb2024),N'')) AS ConversionesWeb,
                   COUNT(*) OVER (PARTITION BY UPPER(TRIM(ClienteID))) AS Repeticiones
            FROM dbo.stg_Clientes
        )
        SELECT *, CASE WHEN ClienteID IS NULL OR ClienteID NOT LIKE 'CLI-[0-9][0-9][0-9][0-9]'
                       THEN N'ClienteID vacío o formato incorrecto'
                  WHEN Repeticiones>1 THEN N'ClienteID duplicado en la fuente'
                  WHEN Nombre IS NULL OR LEN(Nombre)>120 OR Segmento IS NULL OR LEN(Segmento)>60
                    OR Region IS NULL OR LEN(Region)>60 THEN N'Atributos de cliente vacíos o fuera de longitud'
                  WHEN FechaRegistro IS NULL OR FechaRegistro>@FechaCierre THEN N'FechaRegistro inválida al corte'
                  WHEN VisitasWeb IS NULL OR ConversionesWeb IS NULL OR ConversionesWeb NOT BETWEEN 0 AND VisitasWeb
                    THEN N'Visitas o conversiones inválidas'
                  END AS Motivo
        INTO #Clientes FROM Entrada;

        ;WITH Entrada AS (
            SELECT FilaOrigen, UPPER(TRIM(OrdenID)) AS OrdenID, UPPER(TRIM(ClienteID)) AS ClienteID,
                   TRY_CONVERT(date,NULLIF(TRIM(Fecha),N''),23) AS Fecha,
                   NULLIF(TRIM(Categoria),N'') AS Categoria, NULLIF(TRIM(Producto),N'') AS Producto,
                   NULLIF(TRIM(Canal),N'') AS Canal, NULLIF(TRIM(Vendedor),N'') AS Vendedor,
                   NULLIF(TRIM(Region),N'') AS Region,
                   TRY_CONVERT(int,NULLIF(TRIM(Cantidad),N'')) AS Cantidad,
                   TRY_CONVERT(decimal(10,2),NULLIF(TRIM(PrecioUnitario),N'')) AS PrecioUnitario,
                   TRY_CONVERT(decimal(12,2),NULLIF(TRIM(Total),N'')) AS Total,
                   COUNT(*) OVER(PARTITION BY UPPER(TRIM(OrdenID))) AS Repeticiones
            FROM dbo.stg_Ventas
        ), ProductoConflicto AS (
            SELECT Producto FROM Entrada WHERE Categoria IS NOT NULL
            GROUP BY Producto HAVING COUNT(DISTINCT Categoria)>1
        )
        SELECT e.*, CONVERT(bit,IIF(e.Canal=N'Tienda física' AND e.Vendedor IN
                    (N'Equipo E-commerce',N'E-commerce'),1,0)) AS AlertaCanal,
               CONVERT(bit,IIF(e.Fecha<cli.FechaRegistro,1,0)) AS AlertaFechaRegistro,
               CONVERT(bit,IIF(e.Fecha<cli.FechaRegistro OR (e.Canal=N'Tienda física' AND e.Vendedor IN
                    (N'Equipo E-commerce',N'E-commerce')),1,0)) AS FlagCalidad,
               CASE WHEN e.OrdenID IS NULL OR e.OrdenID NOT LIKE 'AR-[0-9][0-9][0-9][0-9][0-9]'
                       THEN N'OrdenID vacío o formato incorrecto'
                    WHEN e.Repeticiones>1 THEN N'OrdenID duplicado en la fuente'
                    WHEN cli.ClienteID IS NULL THEN N'Cliente inexistente o rechazado en Clientes'
                    WHEN e.Fecha IS NULL OR YEAR(e.Fecha)<>2024 THEN N'Fecha de venta inválida o fuera de 2024'
                    WHEN e.Categoria IS NULL OR LEN(e.Categoria)>80 OR e.Producto IS NULL OR LEN(e.Producto)>120
                      OR e.Canal IS NULL OR LEN(e.Canal)>60 OR e.Vendedor IS NULL OR LEN(e.Vendedor)>100
                      OR e.Region IS NULL OR LEN(e.Region)>60 THEN N'Atributo comercial vacío o fuera de longitud'
                    WHEN pc.Producto IS NOT NULL THEN N'Producto asignado a varias categorías en la fuente'
                    WHEN e.Cantidad IS NULL OR e.Cantidad NOT BETWEEN 1 AND 5 THEN N'Cantidad fuera de 1 a 5'
                    WHEN e.PrecioUnitario IS NULL OR e.PrecioUnitario<=0 THEN N'Precio unitario inválido'
                    WHEN e.Total IS NULL OR e.Total<=0 OR ABS(e.Total-e.Cantidad*e.PrecioUnitario)>0.02
                       THEN N'Total difiere de Cantidad × PrecioUnitario por más de $0.02'
               END AS Motivo
        INTO #Ventas
        FROM Entrada e
        LEFT JOIN #Clientes cli ON cli.ClienteID=e.ClienteID AND cli.Motivo IS NULL
        LEFT JOIN ProductoConflicto pc ON pc.Producto=e.Producto
        OPTION (MAX_GRANT_PERCENT=1);

        ;WITH Entrada AS (
            SELECT st.FilaOrigen, NULLIF(TRIM(st.Mes),N'') AS MesOrigen, m.Mes,
                   CASE WHEN m.Mes IS NOT NULL THEN DATEFROMPARTS(2024,m.Mes,1) END AS Fecha,
                   TRY_CONVERT(decimal(14,2),NULLIF(TRIM(st.Ingresos),N'')) AS Ingresos,
                   TRY_CONVERT(decimal(14,2),NULLIF(TRIM(st.CostoVentas),N'')) AS CostoVentas,
                   TRY_CONVERT(decimal(14,2),NULLIF(TRIM(st.GastosOperativos),N'')) AS GastosOperativos,
                   TRY_CONVERT(decimal(14,2),NULLIF(TRIM(st.UtilidadNeta),N'')) AS UtilidadNeta,
                   TRY_CONVERT(decimal(14,2),NULLIF(TRIM(st.FlujoCaja),N'')) AS FlujoCaja,
                   TRY_CONVERT(decimal(14,2),NULLIF(TRIM(st.InversionesRealizadas),N'')) AS InversionesRealizadas,
                   TRY_CONVERT(decimal(18,10),NULLIF(TRIM(st.RetornoInversion),N'')) AS RetornoFuente,
                   COUNT(*) OVER(PARTITION BY m.Mes) AS Repeticiones,
                   CASE WHEN CONCAT(TRIM(st.Ingresos),TRIM(st.CostoVentas),TRIM(st.GastosOperativos),
                          TRIM(st.UtilidadNeta),TRIM(st.FlujoCaja),TRIM(st.InversionesRealizadas),TRIM(st.RetornoInversion))=N''
                          AND (NULLIF(TRIM(st.Mes),N'') IS NULL OR TRIM(st.Mes) LIKE N'Nota%')
                        THEN 1 ELSE 0 END AS Excluir
            FROM dbo.stg_Finanzas st LEFT JOIN @Meses m ON m.Nombre=TRIM(st.Mes)
        )
        SELECT *, TRY_CONVERT(decimal(8,4),RetornoFuente) AS RetornoInversion,
               CASE WHEN Excluir=1 THEN IIF(MesOrigen IS NULL,N'Fila vacía',N'Nota descriptiva')
                    WHEN Mes IS NULL THEN N'Mes no reconocido'
                    WHEN Repeticiones>1 THEN N'Mes duplicado en la fuente'
                    WHEN Ingresos IS NULL OR CostoVentas IS NULL OR GastosOperativos IS NULL OR UtilidadNeta IS NULL
                      OR FlujoCaja IS NULL OR InversionesRealizadas IS NULL
                      OR Ingresos<0 OR CostoVentas<0 OR GastosOperativos<0 OR InversionesRealizadas<0
                       THEN N'Importes financieros inválidos'
                    WHEN ABS(UtilidadNeta-(Ingresos-CostoVentas-GastosOperativos))>0.02
                       THEN N'Utilidad neta difiere por más de $0.02'
                    WHEN (InversionesRealizadas=0 AND RetornoFuente IS NOT NULL) OR
                         (InversionesRealizadas>0 AND (TRY_CONVERT(decimal(8,4),RetornoFuente) IS NULL OR
                          ABS(RetornoFuente-UtilidadNeta/NULLIF(InversionesRealizadas,0))>0.0001))
                       THEN N'Retorno de inversión incompatible con utilidad e inversión'
                END AS Motivo
        INTO #Finanzas FROM Entrada;

        INSERT dbo.DimRegion (NombreRegion)
        SELECT src.Region FROM (
            SELECT Region FROM #Clientes WHERE Motivo IS NULL
            UNION SELECT Region FROM #Ventas WHERE Motivo IS NULL
        ) src WHERE NOT EXISTS (SELECT 1 FROM dbo.DimRegion d WHERE d.NombreRegion=src.Region);
        INSERT dbo.DimCanal (NombreCanal)
        SELECT DISTINCT Canal FROM #Ventas v WHERE Motivo IS NULL
            AND NOT EXISTS (SELECT 1 FROM dbo.DimCanal d WHERE d.NombreCanal=v.Canal);
        INSERT dbo.DimVendedor (NombreEquipo, Sede)
        SELECT DISTINCT Vendedor, IIF(Vendedor LIKE N'Equipo %',SUBSTRING(Vendedor,8,100),Vendedor)
        FROM #Ventas v WHERE Motivo IS NULL
            AND NOT EXISTS (SELECT 1 FROM dbo.DimVendedor d WHERE d.NombreEquipo=v.Vendedor);
        ;WITH Productos AS (
            SELECT Producto, MIN(Categoria) AS Categoria, AVG(PrecioUnitario) AS PrecioReferencia
            FROM #Ventas WHERE Motivo IS NULL GROUP BY Producto
        )
        MERGE dbo.DimProducto WITH (HOLDLOCK) AS dst USING Productos AS src ON dst.NombreProducto=src.Producto
        WHEN MATCHED AND (dst.Categoria<>src.Categoria OR dst.PrecioReferencia<>CONVERT(decimal(10,2),src.PrecioReferencia))
            THEN UPDATE SET Categoria=src.Categoria, PrecioReferencia=src.PrecioReferencia
        WHEN NOT MATCHED THEN INSERT (NombreProducto,Categoria,PrecioReferencia)
            VALUES (src.Producto,src.Categoria,src.PrecioReferencia);

        SELECT c.*, r.RegionKey,
            DATEDIFF(year,c.FechaRegistro,@FechaCierre)
            - IIF(DATEADD(year,DATEDIFF(year,c.FechaRegistro,@FechaCierre),c.FechaRegistro)>@FechaCierre,1,0) AS AntiguedadAnios
        INTO #ClienteVersion
        FROM #Clientes c JOIN dbo.DimRegion r ON r.NombreRegion=c.Region WHERE c.Motivo IS NULL;

        -- El primer perfil conocido se aplica a todo el período de observación.
        -- FechaRegistro se conserva como atributo fuente, independiente de la vigencia dimensional.
        SELECT src.*, dst.ClienteKey AS ClienteAnterior,
            IIF(dst.ClienteKey IS NULL, CONVERT(datetime2(3),'20240101'), @FechaVigencia) AS NuevaVigenciaDesde
        INTO #ClienteCambios
        FROM #ClienteVersion src LEFT JOIN dbo.DimCliente dst ON dst.ClienteID=src.ClienteID AND dst.EsActual=1
        WHERE dst.ClienteKey IS NULL OR dst.Nombre<>src.Nombre OR dst.Segmento<>src.Segmento
            OR dst.RegionResidenciaKey<>src.RegionKey OR dst.FechaRegistro<>src.FechaRegistro;

        IF EXISTS (SELECT 1 FROM #ClienteCambios src JOIN dbo.DimCliente dst ON dst.ClienteKey=src.ClienteAnterior
                   WHERE @FechaVigencia<=dst.VigenciaDesde OR @FechaVigencia < src.FechaRegistro)
            THROW 51004, N'La vigencia de los cambios SCD2 debe ser posterior a la revisión existente.', 1;
        UPDATE dst SET EsActual=0, VigenciaHasta=@FechaVigencia
        FROM dbo.DimCliente dst JOIN #ClienteCambios src ON src.ClienteAnterior=dst.ClienteKey;
        INSERT dbo.DimCliente (ClienteID,Nombre,Segmento,RegionResidenciaKey,RegionResidencia,FechaRegistro,
                               AntiguedadAnios,VigenciaDesde,EsActual)
        SELECT ClienteID,Nombre,Segmento,RegionKey,Region,FechaRegistro,AntiguedadAnios,NuevaVigenciaDesde,1
        FROM #ClienteCambios;

        UPDATE v SET Motivo=N'Cliente sin versión histórica para la fecha de venta'
        FROM #Ventas v WHERE v.Motivo IS NULL AND NOT EXISTS (
            SELECT 1 FROM dbo.DimCliente c WHERE c.ClienteID=v.ClienteID
                AND c.VigenciaDesde<=v.Fecha AND (c.VigenciaHasta IS NULL OR c.VigenciaHasta>v.Fecha));
        ;WITH Ventas AS (
            SELECT v.OrdenID, t.TiempoKey, c.ClienteKey, p.ProductoKey, ca.CanalKey, ve.VendedorKey,
                   r.RegionKey, v.Cantidad, v.PrecioUnitario, v.Total, v.FlagCalidad
            FROM #Ventas v
            JOIN dbo.DimTiempo t ON t.Fecha=v.Fecha
            JOIN dbo.DimCliente c ON c.ClienteID=v.ClienteID
                AND c.VigenciaDesde<=v.Fecha AND (c.VigenciaHasta IS NULL OR c.VigenciaHasta>v.Fecha)
            JOIN dbo.DimProducto p ON p.NombreProducto=v.Producto
            JOIN dbo.DimCanal ca ON ca.NombreCanal=v.Canal
            JOIN dbo.DimVendedor ve ON ve.NombreEquipo=v.Vendedor
            JOIN dbo.DimRegion r ON r.NombreRegion=v.Region
            WHERE v.Motivo IS NULL
        )
        MERGE dbo.FactVentas WITH (HOLDLOCK) AS dst USING Ventas AS src ON dst.OrdenID=src.OrdenID
        WHEN MATCHED THEN UPDATE SET TiempoKey=src.TiempoKey,ClienteKey=src.ClienteKey,
            ProductoKey=src.ProductoKey,CanalKey=src.CanalKey,VendedorKey=src.VendedorKey,RegionKey=src.RegionKey,
            Cantidad=src.Cantidad,PrecioUnitario=src.PrecioUnitario,Total=src.Total,FlagCalidad=src.FlagCalidad
        WHEN NOT MATCHED THEN INSERT (OrdenID,TiempoKey,ClienteKey,ProductoKey,CanalKey,VendedorKey,RegionKey,
            Cantidad,PrecioUnitario,Total,FlagCalidad)
        VALUES (src.OrdenID,src.TiempoKey,src.ClienteKey,src.ProductoKey,src.CanalKey,src.VendedorKey,src.RegionKey,
            src.Cantidad,src.PrecioUnitario,src.Total,src.FlagCalidad)
        OPTION (LOOP JOIN, MAX_GRANT_PERCENT=1, MAXDOP 1);

        ;WITH Finanzas AS (
            SELECT t.TiempoKey,f.Ingresos,f.CostoVentas,f.GastosOperativos,f.UtilidadNeta,
                f.FlujoCaja,f.InversionesRealizadas,f.RetornoInversion
            FROM #Finanzas f JOIN dbo.DimTiempo t ON t.Fecha=f.Fecha WHERE f.Motivo IS NULL
        )
        MERGE dbo.FactFinanzasMensual WITH (HOLDLOCK) AS dst USING Finanzas AS src ON dst.TiempoKey=src.TiempoKey
        WHEN MATCHED THEN UPDATE SET Ingresos=src.Ingresos,CostoVentas=src.CostoVentas,GastosOperativos=src.GastosOperativos,
            UtilidadNeta=src.UtilidadNeta,FlujoCaja=src.FlujoCaja,InversionesRealizadas=src.InversionesRealizadas,
            RetornoInversion=src.RetornoInversion
        WHEN NOT MATCHED THEN INSERT (TiempoKey,Ingresos,CostoVentas,GastosOperativos,UtilidadNeta,FlujoCaja,
            InversionesRealizadas,RetornoInversion)
        VALUES (src.TiempoKey,src.Ingresos,src.CostoVentas,src.GastosOperativos,src.UtilidadNeta,src.FlujoCaja,
            src.InversionesRealizadas,src.RetornoInversion)
        OPTION (LOOP JOIN, MAX_GRANT_PERCENT=1, MAXDOP 1);

        DECLARE @CorteExclusivo datetime2(3)=DATEADD(day,1,@FechaCierre);
        ;WITH Actividad AS (
            SELECT c.ClienteKey, c.RegionResidenciaKey AS RegionKey, src.VisitasWeb, src.ConversionesWeb,
                   previo.ActividadKey
            FROM #Clientes src JOIN dbo.DimCliente c ON c.ClienteID=src.ClienteID AND c.VigenciaDesde<@CorteExclusivo
                AND (c.VigenciaHasta IS NULL OR c.VigenciaHasta>=@CorteExclusivo)
            LEFT JOIN (
                SELECT w.ActividadKey, d.ClienteID FROM dbo.FactActividadWeb w
                JOIN dbo.DimCliente d ON d.ClienteKey=w.ClienteKey WHERE w.TiempoKey=20241231
            ) previo ON previo.ClienteID=src.ClienteID WHERE src.Motivo IS NULL
        )
        MERGE dbo.FactActividadWeb WITH (HOLDLOCK) AS dst USING Actividad AS src ON dst.ActividadKey=src.ActividadKey
        WHEN MATCHED THEN UPDATE SET ClienteKey=src.ClienteKey,RegionKey=src.RegionKey,
            VisitasWeb=src.VisitasWeb,ConversionesWeb=src.ConversionesWeb
        WHEN NOT MATCHED THEN INSERT (ClienteKey,TiempoKey,RegionKey,VisitasWeb,ConversionesWeb)
        VALUES (src.ClienteKey,20241231,src.RegionKey,src.VisitasWeb,src.ConversionesWeb)
        OPTION (LOOP JOIN, MAX_GRANT_PERCENT=1, MAXDOP 1);

        DECLARE @Extraidos int=(SELECT COUNT(*) FROM #Clientes)+(SELECT COUNT(*) FROM #Ventas)+(SELECT COUNT(*) FROM #Finanzas);
        DECLARE @Rechazados int=(SELECT COUNT(*) FROM #Clientes WHERE Motivo IS NOT NULL)
            +(SELECT COUNT(*) FROM #Ventas WHERE Motivo IS NOT NULL)
            +(SELECT COUNT(*) FROM #Finanzas WHERE Motivo IS NOT NULL AND Excluir=0);
        DECLARE @Excluidos int=(SELECT COUNT(*) FROM #Finanzas WHERE Excluir=1);
        DECLARE @Alertas int=(SELECT COUNT(*) FROM #Ventas WHERE Motivo IS NULL AND FlagCalidad=1);
        DECLARE @CargaID bigint;
        INSERT dbo.etl_Bitacora (Origen,InicioUTC,FinUTC,Estado,Extraidos,Cargados,Rechazados,Excluidos,Alertas)
        VALUES (@Origen,@Inicio,SYSUTCDATETIME(),IIF(@Rechazados+@Alertas=0,'OK','OK_CON_ALERTAS'),
                @Extraidos,@Extraidos-@Rechazados-@Excluidos,@Rechazados,@Excluidos,@Alertas);
        SET @CargaID=SCOPE_IDENTITY();
        INSERT dbo.etl_Errores (CargaID,Hoja,FilaOrigen,Identificador,Severidad,Motivo)
        SELECT @CargaID,N'Clientes',FilaOrigen,ClienteID,'RECHAZO',Motivo FROM #Clientes WHERE Motivo IS NOT NULL
        UNION ALL SELECT @CargaID,N'Ventas',FilaOrigen,OrdenID,'RECHAZO',Motivo FROM #Ventas WHERE Motivo IS NOT NULL
        UNION ALL SELECT @CargaID,N'Finanzas_Mensual',FilaOrigen,MesOrigen,IIF(Excluir=1,'EXCLUSION','RECHAZO'),Motivo
            FROM #Finanzas WHERE Motivo IS NOT NULL
        UNION ALL SELECT @CargaID,N'Ventas',FilaOrigen,OrdenID,'ALERTA',
            N'Venta física asignada al equipo E-commerce. Se conserva.'
            FROM #Ventas WHERE Motivo IS NULL AND AlertaCanal=1
        UNION ALL SELECT @CargaID,N'Ventas',FilaOrigen,OrdenID,'ALERTA',
            N'Fecha de venta anterior a FechaRegistro. Se conserva por tratarse de fechas válidas.'
            FROM #Ventas WHERE Motivo IS NULL AND AlertaFechaRegistro=1;

        IF @TransaccionPropia=1 COMMIT;
        EXEC sys.sp_set_session_context N'AndinaInicio', NULL;
        IF APPLOCK_MODE(N'public', N'AndinaRetail:staging', 'Session')='Exclusive'
            EXEC sys.sp_releaseapplock @Resource=N'AndinaRetail:staging', @LockOwner='Session';
        SELECT CargaID,Estado,Extraidos,Cargados,Rechazados,Excluidos,Alertas
        FROM dbo.etl_Bitacora WHERE CargaID=@CargaID;
    END TRY
    BEGIN CATCH
        DECLARE @Mensaje nvarchar(2048)=ERROR_MESSAGE();
        IF @TransaccionPropia=1
        BEGIN
            IF XACT_STATE()<>0 ROLLBACK;
            EXEC dbo.usp_RegistrarFallo @Origen,@Mensaje;
        END;
        THROW;
    END CATCH;
END;
GO
-- Los catálogos del Excel aportan etiquetas sin código de negocio independiente.
-- Una corrección explícita de etiqueta retiene su clave sustituta y sus referencias.
CREATE OR ALTER PROCEDURE dbo.usp_CorregirEtiquetaCatalogo
    @Catalogo sysname, @NombreAnterior nvarchar(120), @NombreNuevo nvarchar(120)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    SET @NombreAnterior=TRIM(@NombreAnterior);
    SET @NombreNuevo=TRIM(@NombreNuevo);
    IF @NombreAnterior IS NULL OR NULLIF(@NombreNuevo,N'') IS NULL
        THROW 51005,N'Indique las dos etiquetas del catálogo.',1;
    IF @Catalogo IS NULL OR @Catalogo NOT IN (N'Region',N'Canal',N'Producto',N'Vendedor')
        THROW 51006,N'Catálogo sin corrección SCD Tipo 1.',1;
    IF (@Catalogo IN (N'Region',N'Canal') AND LEN(@NombreNuevo)>60)
        OR (@Catalogo=N'Vendedor' AND LEN(@NombreNuevo)>100)
        THROW 51007,N'La etiqueta supera la longitud permitida.',1;
    DECLARE @Bloqueo int, @Filas int;
    BEGIN TRY
        BEGIN TRANSACTION;
        EXEC @Bloqueo=sys.sp_getapplock @Resource=N'AndinaRetail:carga',
            @LockMode='Exclusive', @LockOwner='Transaction', @LockTimeout=30000;
        IF @Bloqueo < 0 THROW 51002,N'No se obtuvo el bloqueo de actualización del DW.',1;
        IF @Catalogo=N'Region'
        BEGIN
            DECLARE @RegionKey int=(SELECT RegionKey FROM dbo.DimRegion WHERE NombreRegion=@NombreAnterior);
            UPDATE dbo.DimRegion SET NombreRegion=@NombreNuevo WHERE RegionKey=@RegionKey;
            SET @Filas=@@ROWCOUNT;
            UPDATE dbo.DimCliente SET RegionResidencia=@NombreNuevo WHERE RegionResidenciaKey=@RegionKey;
        END
        ELSE IF @Catalogo=N'Canal'
        BEGIN
            UPDATE dbo.DimCanal SET NombreCanal=@NombreNuevo WHERE NombreCanal=@NombreAnterior;
            SET @Filas=@@ROWCOUNT;
        END
        ELSE IF @Catalogo=N'Producto'
        BEGIN
            UPDATE dbo.DimProducto SET NombreProducto=@NombreNuevo WHERE NombreProducto=@NombreAnterior;
            SET @Filas=@@ROWCOUNT;
        END
        ELSE
        BEGIN
            UPDATE dbo.DimVendedor SET NombreEquipo=@NombreNuevo,
              Sede=IIF(@NombreNuevo LIKE N'Equipo %',SUBSTRING(@NombreNuevo,8,100),@NombreNuevo)
            WHERE NombreEquipo=@NombreAnterior;
            SET @Filas=@@ROWCOUNT;
        END;
        IF @Filas<>1 THROW 51008,N'No se encontró la etiqueta anterior en el catálogo.',1;
        COMMIT;
    END TRY
    BEGIN CATCH
        IF XACT_STATE()<>0 ROLLBACK;
        THROW;
    END CATCH;
END;
GO
