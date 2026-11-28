USE DW_AndinaRetailCorp;
GO
IF OBJECT_ID(N'dbo.stg_Clientes', N'U') IS NULL
CREATE TABLE dbo.stg_Clientes (
    FilaOrigen int NULL, ClienteID nvarchar(255) NULL, Nombre nvarchar(255) NULL,
    Segmento nvarchar(255) NULL, Region nvarchar(255) NULL, FechaRegistro nvarchar(255) NULL,
    VisitasWeb2024 nvarchar(255) NULL, ConversionesWeb2024 nvarchar(255) NULL
);
IF OBJECT_ID(N'dbo.stg_Ventas', N'U') IS NULL
CREATE TABLE dbo.stg_Ventas (
    FilaOrigen int NULL, OrdenID nvarchar(255) NULL, Fecha nvarchar(255) NULL,
    ClienteID nvarchar(255) NULL, Categoria nvarchar(255) NULL, Producto nvarchar(255) NULL,
    Canal nvarchar(255) NULL, Cantidad nvarchar(255) NULL, PrecioUnitario nvarchar(255) NULL,
    Total nvarchar(255) NULL, Vendedor nvarchar(255) NULL, Region nvarchar(255) NULL
);
IF OBJECT_ID(N'dbo.stg_Finanzas', N'U') IS NULL
CREATE TABLE dbo.stg_Finanzas (
    FilaOrigen int NULL, Mes nvarchar(255) NULL, Ingresos nvarchar(255) NULL,
    CostoVentas nvarchar(255) NULL, GastosOperativos nvarchar(255) NULL,
    UtilidadNeta nvarchar(255) NULL, FlujoCaja nvarchar(255) NULL,
    InversionesRealizadas nvarchar(255) NULL, RetornoInversion nvarchar(255) NULL
);
IF OBJECT_ID(N'dbo.etl_Bitacora', N'U') IS NULL
CREATE TABLE dbo.etl_Bitacora (
    CargaID bigint IDENTITY CONSTRAINT PK_etl_Bitacora PRIMARY KEY,
    Origen nvarchar(256) NOT NULL,
    InicioUTC datetime2(3) NOT NULL, FinUTC datetime2(3) NOT NULL,
    DuracionMs AS DATEDIFF_BIG(millisecond, InicioUTC, FinUTC),
    Estado varchar(24) NOT NULL CONSTRAINT CK_etl_Estado CHECK (Estado IN ('OK','OK_CON_ALERTAS','FALLIDO')),
    Extraidos int NOT NULL, Cargados int NOT NULL, Rechazados int NOT NULL,
    Excluidos int NOT NULL, Alertas int NOT NULL, Mensaje nvarchar(2048) NULL,
    CONSTRAINT CK_etl_BitacoraConteo CHECK (Extraidos = Cargados + Rechazados + Excluidos)
);
IF OBJECT_ID(N'dbo.etl_Errores', N'U') IS NULL
CREATE TABLE dbo.etl_Errores (
    ErrorID bigint IDENTITY CONSTRAINT PK_etl_Errores PRIMARY KEY,
    CargaID bigint NOT NULL CONSTRAINT FK_etl_Errores_Bitacora REFERENCES dbo.etl_Bitacora(CargaID),
    Hoja nvarchar(30) NOT NULL, FilaOrigen int NULL, Identificador nvarchar(255) NULL,
    Severidad varchar(12) NOT NULL CONSTRAINT CK_etl_Severidad CHECK (Severidad IN ('RECHAZO','ALERTA','EXCLUSION')),
    Motivo nvarchar(240) NOT NULL
);
GO
