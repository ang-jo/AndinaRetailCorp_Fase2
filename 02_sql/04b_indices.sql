USE DW_AndinaRetailCorp;
GO
SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET ARITHABORT ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET NUMERIC_ROUNDABORT OFF;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID(N'dbo.DimCliente') AND name=N'UX_DimCliente_Actual')
    CREATE UNIQUE INDEX UX_DimCliente_Actual ON dbo.DimCliente(ClienteID) WHERE EsActual=1;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID(N'dbo.FactVentas') AND name=N'IX_FactVentas_Cliente')
    CREATE INDEX IX_FactVentas_Cliente ON dbo.FactVentas(ClienteKey) INCLUDE (OrdenID, Total);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID(N'dbo.FactVentas') AND name=N'IX_FactVentas_Tiempo')
    CREATE INDEX IX_FactVentas_Tiempo ON dbo.FactVentas(TiempoKey, CanalKey, RegionKey) INCLUDE (Total);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID(N'dbo.FactVentas') AND name=N'IX_FactVentas_Producto')
    CREATE INDEX IX_FactVentas_Producto ON dbo.FactVentas(ProductoKey) INCLUDE (Total);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID(N'dbo.FactVentas') AND name=N'IX_FactVentas_Vendedor')
    CREATE INDEX IX_FactVentas_Vendedor ON dbo.FactVentas(VendedorKey) INCLUDE (Total);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID(N'dbo.FactActividadWeb') AND name=N'IX_FactActividadWeb_Region')
    CREATE INDEX IX_FactActividadWeb_Region ON dbo.FactActividadWeb(RegionKey) INCLUDE (VisitasWeb, ConversionesWeb);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=OBJECT_ID(N'dbo.etl_Errores') AND name=N'IX_etl_Errores_Carga')
    CREATE INDEX IX_etl_Errores_Carga ON dbo.etl_Errores(CargaID, Severidad);
GO
