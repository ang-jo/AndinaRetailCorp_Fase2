USE master;
GO
IF DB_ID(N'DW_AndinaRetailCorp') IS NULL
    CREATE DATABASE DW_AndinaRetailCorp;
GO
USE DW_AndinaRetailCorp;
GO
SELECT DB_NAME() AS BaseDatos, CONVERT(varchar(32), SERVERPROPERTY('ProductVersion')) AS VersionSQL,
       compatibility_level AS Compatibilidad, create_date AS FechaCreacion
FROM sys.databases WHERE database_id = DB_ID();
GO
