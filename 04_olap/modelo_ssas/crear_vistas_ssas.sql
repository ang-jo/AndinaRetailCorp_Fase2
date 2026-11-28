USE DW_AndinaRetailCorp;
GO
CREATE OR ALTER VIEW dbo.v_ssas_Tiempo AS
SELECT TiempoKey, Fecha, CONVERT(char(10), Fecha, 23) AS FechaISO,
       CONVERT(int, Anio) AS Anio, Anio * 10 + Semestre AS SemestreKey, CONCAT(N'S', Semestre, N' ', Anio) AS EtiquetaSemestre,
       Anio * 10 + Trimestre AS TrimestreKey, CONCAT(N'T', Trimestre, N' ', Anio) AS EtiquetaTrimestre,
       TiempoKey / 100 AS MesKey, CONCAT(TRIM(NombreMes), N' ', Anio) AS EtiquetaMes
FROM dbo.DimTiempo;
GO
CREATE OR ALTER VIEW dbo.v_ssas_Finanzas AS
SELECT FinanzasKey, TiempoKey, TiempoKey / 100 AS MesKey, Ingresos, CostoVentas,
       GastosOperativos, UtilidadNeta, FlujoCaja, InversionesRealizadas
FROM dbo.FactFinanzasMensual;
GO
CREATE OR ALTER VIEW dbo.v_ssas_Web AS
SELECT ActividadKey, ClienteKey, TiempoKey, TiempoKey / 10000 AS Anio, RegionKey,
       VisitasWeb, ConversionesWeb
FROM dbo.FactActividadWeb;
GO
