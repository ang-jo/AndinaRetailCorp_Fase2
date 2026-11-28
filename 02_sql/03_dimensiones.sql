USE DW_AndinaRetailCorp;
GO
IF OBJECT_ID(N'dbo.DimTiempo', N'U') IS NULL
CREATE TABLE dbo.DimTiempo (
    TiempoKey int CONSTRAINT PK_DimTiempo PRIMARY KEY,
    Fecha date NOT NULL CONSTRAINT UQ_DimTiempo_Fecha UNIQUE,
    Dia tinyint NOT NULL, DiaSemana nvarchar(12) NOT NULL,
    Mes tinyint NOT NULL, NombreMes nvarchar(12) NOT NULL,
    Trimestre tinyint NOT NULL, Semestre tinyint NOT NULL, Anio smallint NOT NULL,
    CONSTRAINT CK_DimTiempo_Calendario CHECK (
        Anio = 2024 AND YEAR(Fecha) = Anio AND MONTH(Fecha) = Mes AND DAY(Fecha) = Dia
        AND Trimestre = DATEPART(quarter, Fecha) AND Semestre = (Mes + 5) / 6
        AND TiempoKey = 10000 * Anio + 100 * Mes + Dia
    )
);
IF OBJECT_ID(N'dbo.DimRegion', N'U') IS NULL
CREATE TABLE dbo.DimRegion (
    RegionKey int IDENTITY CONSTRAINT PK_DimRegion PRIMARY KEY,
    NombreRegion nvarchar(60) NOT NULL CONSTRAINT UQ_DimRegion_Nombre UNIQUE
);
IF OBJECT_ID(N'dbo.DimCliente', N'U') IS NULL
CREATE TABLE dbo.DimCliente (
    ClienteKey int IDENTITY CONSTRAINT PK_DimCliente PRIMARY KEY,
    ClienteID varchar(10) NOT NULL, Nombre nvarchar(120) NOT NULL,
    Segmento nvarchar(60) NOT NULL,
    RegionResidenciaKey int NOT NULL CONSTRAINT FK_DimCliente_RegionResidencia REFERENCES dbo.DimRegion(RegionKey),
    RegionResidencia nvarchar(60) NOT NULL, FechaRegistro date NOT NULL, AntiguedadAnios smallint NOT NULL,
    VigenciaDesde datetime2(3) NOT NULL, VigenciaHasta datetime2(3) NULL, EsActual bit NOT NULL,
    CONSTRAINT UQ_DimCliente_Version UNIQUE (ClienteID, VigenciaDesde),
    CONSTRAINT CK_DimCliente_Vigencia CHECK (
        (EsActual = 1 AND VigenciaHasta IS NULL) OR
        (EsActual = 0 AND VigenciaHasta > VigenciaDesde)
    ),
    CONSTRAINT CK_DimCliente_Antiguedad CHECK (AntiguedadAnios >= 0)
);
IF OBJECT_ID(N'dbo.DimProducto', N'U') IS NULL
CREATE TABLE dbo.DimProducto (
    ProductoKey int IDENTITY CONSTRAINT PK_DimProducto PRIMARY KEY,
    NombreProducto nvarchar(120) NOT NULL CONSTRAINT UQ_DimProducto_Nombre UNIQUE,
    Categoria nvarchar(80) NOT NULL, PrecioReferencia decimal(10,2) NOT NULL,
    CONSTRAINT CK_DimProducto_Precio CHECK (PrecioReferencia > 0)
);
IF OBJECT_ID(N'dbo.DimCanal', N'U') IS NULL
CREATE TABLE dbo.DimCanal (
    CanalKey int IDENTITY CONSTRAINT PK_DimCanal PRIMARY KEY,
    NombreCanal nvarchar(60) NOT NULL CONSTRAINT UQ_DimCanal_Nombre UNIQUE
);
IF OBJECT_ID(N'dbo.DimVendedor', N'U') IS NULL
CREATE TABLE dbo.DimVendedor (
    VendedorKey int IDENTITY CONSTRAINT PK_DimVendedor PRIMARY KEY,
    NombreEquipo nvarchar(100) NOT NULL CONSTRAINT UQ_DimVendedor_Nombre UNIQUE,
    Sede nvarchar(100) NOT NULL
);
GO
