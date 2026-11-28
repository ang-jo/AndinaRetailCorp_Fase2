USE DW_AndinaRetailCorp;
GO
IF OBJECT_ID(N'dbo.FactVentas', N'U') IS NULL
CREATE TABLE dbo.FactVentas (
    VentaKey int IDENTITY CONSTRAINT PK_FactVentas PRIMARY KEY,
    OrdenID varchar(10) NOT NULL CONSTRAINT UQ_FactVentas_Orden UNIQUE,
    TiempoKey int NOT NULL CONSTRAINT FK_FactVentas_Tiempo REFERENCES dbo.DimTiempo(TiempoKey),
    ClienteKey int NOT NULL CONSTRAINT FK_FactVentas_Cliente REFERENCES dbo.DimCliente(ClienteKey),
    ProductoKey int NOT NULL CONSTRAINT FK_FactVentas_Producto REFERENCES dbo.DimProducto(ProductoKey),
    CanalKey int NOT NULL CONSTRAINT FK_FactVentas_Canal REFERENCES dbo.DimCanal(CanalKey),
    VendedorKey int NOT NULL CONSTRAINT FK_FactVentas_Vendedor REFERENCES dbo.DimVendedor(VendedorKey),
    RegionKey int NOT NULL CONSTRAINT FK_FactVentas_RegionVenta REFERENCES dbo.DimRegion(RegionKey),
    Cantidad int NOT NULL, PrecioUnitario decimal(10,2) NOT NULL, Total decimal(12,2) NOT NULL,
    FlagCalidad bit NOT NULL CONSTRAINT DF_FactVentas_FlagCalidad DEFAULT(0),
    CONSTRAINT CK_FactVentas_Cantidad CHECK (Cantidad BETWEEN 1 AND 5),
    CONSTRAINT CK_FactVentas_Precio CHECK (PrecioUnitario > 0),
    CONSTRAINT CK_FactVentas_Total CHECK (Total > 0 AND ABS(Total - Cantidad * PrecioUnitario) <= 0.02)
);
IF OBJECT_ID(N'dbo.FactFinanzasMensual', N'U') IS NULL
CREATE TABLE dbo.FactFinanzasMensual (
    FinanzasKey int IDENTITY CONSTRAINT PK_FactFinanzasMensual PRIMARY KEY,
    TiempoKey int NOT NULL CONSTRAINT UQ_FactFinanzasMensual_Mes UNIQUE
        CONSTRAINT FK_FactFinanzasMensual_Tiempo REFERENCES dbo.DimTiempo(TiempoKey),
    Ingresos decimal(14,2) NOT NULL, CostoVentas decimal(14,2) NOT NULL,
    GastosOperativos decimal(14,2) NOT NULL, UtilidadNeta decimal(14,2) NOT NULL,
    FlujoCaja decimal(14,2) NOT NULL, InversionesRealizadas decimal(14,2) NOT NULL,
    RetornoInversion decimal(8,4) NULL,
    CONSTRAINT CK_FactFinanzasMensual_Mes CHECK (TiempoKey % 100 = 1),
    CONSTRAINT CK_FactFinanzasMensual_Importes CHECK (
        Ingresos >= 0 AND CostoVentas >= 0 AND GastosOperativos >= 0 AND InversionesRealizadas >= 0
        AND ABS(UtilidadNeta - (Ingresos - CostoVentas - GastosOperativos)) <= 0.02
    ),
    CONSTRAINT CK_FactFinanzasMensual_Retorno CHECK (
        (InversionesRealizadas = 0 AND RetornoInversion IS NULL) OR
        (InversionesRealizadas > 0 AND RetornoInversion IS NOT NULL
         AND ABS(RetornoInversion - UtilidadNeta / NULLIF(InversionesRealizadas, 0)) <= 0.0001)
    )
);
IF OBJECT_ID(N'dbo.FactActividadWeb', N'U') IS NULL
CREATE TABLE dbo.FactActividadWeb (
    ActividadKey int IDENTITY CONSTRAINT PK_FactActividadWeb PRIMARY KEY,
    ClienteKey int NOT NULL CONSTRAINT FK_FactActividadWeb_Cliente REFERENCES dbo.DimCliente(ClienteKey),
    TiempoKey int NOT NULL CONSTRAINT FK_FactActividadWeb_Tiempo REFERENCES dbo.DimTiempo(TiempoKey),
    RegionKey int NOT NULL CONSTRAINT FK_FactActividadWeb_RegionResidencia REFERENCES dbo.DimRegion(RegionKey),
    VisitasWeb int NOT NULL, ConversionesWeb int NOT NULL,
    CONSTRAINT UQ_FactActividadWeb_ClientePeriodo UNIQUE (ClienteKey, TiempoKey),
    CONSTRAINT CK_FactActividadWeb_Periodo CHECK (TiempoKey = 20241231),
    CONSTRAINT CK_FactActividadWeb_Conversion CHECK (ConversionesWeb BETWEEN 0 AND VisitasWeb)
);
GO
