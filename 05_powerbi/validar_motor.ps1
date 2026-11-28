param(
    [Parameter(Mandatory=$true)][ValidateRange(1024,65535)][int]$Puerto,
    [string]$ServidorSQL = '.\SQLEXPRESS',
    [string]$BibliotecaAdomd = 'C:\Program Files\Microsoft Power BI Desktop\bin\Microsoft.PowerBI.AdomdClient.dll',
    [string]$Salida = (Join-Path $PSScriptRoot '..\11_pruebas\validacion_powerbi.json')
)

$ErrorActionPreference = 'Stop'
Add-Type -Path $BibliotecaAdomd

function Leer-Resultados($conexion, [string]$consulta) {
    $comando = $conexion.CreateCommand()
    $comando.CommandText = $consulta
    $lector = $comando.ExecuteReader()
    try {
        do {
            $filas = [System.Collections.Generic.List[object]]::new()
            while ($lector.Read()) {
                $fila = [ordered]@{}
                for ($i = 0; $i -lt $lector.FieldCount; $i++) {
                    $fila[$lector.GetName($i)] = if ($lector.IsDBNull($i)) { $null } else { $lector.GetValue($i) }
                }
                $filas.Add([pscustomobject]$fila)
            }
            [pscustomobject]@{ Filas = @($filas.ToArray()) }
        } while ($lector.NextResult())
    }
    finally {
        $lector.Dispose()
        $comando.Dispose()
    }
}

function Confirmar-Cifra([double]$model, [double]$sql, [string]$etiqueta, [double]$tolerancia = 0.00001) {
    if ([Math]::Abs($model - $sql) -gt $tolerancia) {
        throw "Diferencia en $etiqueta. Power BI=$model SQL Server=$sql."
    }
}

$dax = @'
EVALUATE ROW (
 "Ingresos", [Ingresos contables], "Utilidad", [Utilidad neta],
 "Ventas", [Ventas transaccionales], "MargenBruto", [Margen bruto],
 "MargenNeto", [Margen neto], "ROI", [ROI], "Flujo", [Flujo de caja],
 "GastosRatio", [Índice de gastos operativos], "Ordenes", [Órdenes],
 "Clientes", [Clientes con compra], "Visitas", [Visitas web anuales],
 "Conversiones", [Conversiones web anuales], "Conversion", [Conversión web],
 "VentaCliente", [Ventas por cliente], "Ticket", [Ticket promedio],
 "ClienteCluster", SUMX(VALUES(PerfilCluster[NombreCluster]), [Clientes registrados]),
 "VisitasConFiltroEnero", CALCULATE([Visitas web anuales], DimMes[MesVisual] = "Ene"),
 "CrecimientoIngresosEnero", CALCULATE([Crecimiento mensual de ingresos], DimMes[MesVisual] = "Ene"),
 "CrecimientoVentasEnero", CALCULATE([Crecimiento mensual de ventas], DimMes[MesVisual] = "Ene"),
 "VentasEcommerce", CALCULATE([Ventas transaccionales], DimCanal[NombreCanal] = "E-commerce"),
 "CuotaEcommerce", [Ventas E-commerce],
 "FinanzasAlFiltrarCanal", CALCULATE([Ingresos contables], DimCanal[NombreCanal] = "E-commerce")
)
'@

$sql = @'
WITH fin AS (
 SELECT SUM(Ingresos) Ingresos, SUM(UtilidadNeta) Utilidad, SUM(FlujoCaja) Flujo,
   SUM(CostoVentas) Costo, SUM(GastosOperativos) Gastos, SUM(InversionesRealizadas) Inversiones
 FROM dbo.FactFinanzasMensual
), com AS (
 SELECT SUM(v.Total) Ventas, COUNT(DISTINCT v.OrdenID) Ordenes, COUNT(DISTINCT cl.ClienteID) Clientes,
   SUM(CASE WHEN ca.NombreCanal=N'E-commerce' THEN v.Total ELSE 0 END) VentasEcommerce
 FROM dbo.FactVentas AS v JOIN dbo.DimCliente AS cl ON v.ClienteKey=cl.ClienteKey
 JOIN dbo.DimCanal AS ca ON v.CanalKey=ca.CanalKey
), web AS (
 SELECT SUM(VisitasWeb) Visitas, SUM(ConversionesWeb) Conversiones
 FROM dbo.FactActividadWeb
)
SELECT Ingresos, Utilidad, Ventas, (Ingresos-Costo)*1.0/NULLIF(Ingresos,0) MargenBruto,
 Utilidad*1.0/NULLIF(Ingresos,0) MargenNeto, Utilidad*1.0/NULLIF(Inversiones,0) ROI,
 Flujo, Gastos*1.0/NULLIF(Ingresos,0) GastosRatio, Ordenes, Clientes, Visitas, Conversiones,
 Conversiones*1.0/NULLIF(Visitas,0) Conversion, Ventas*1.0/NULLIF(Clientes,0) VentaCliente,
 Ventas*1.0/NULLIF(Ordenes,0) Ticket, VentasEcommerce,
 VentasEcommerce*1.0/NULLIF(Ventas,0) CuotaEcommerce
FROM fin CROSS JOIN com CROSS JOIN web;
'@

$daxMes = @'
EVALUATE
SUMMARIZECOLUMNS(
 DimMes[InicioMes],
 "Ventas", [Ventas transaccionales],
 "Ingresos", [Ingresos contables],
 "CrecimientoVentas", [Crecimiento mensual de ventas],
 "CrecimientoIngresos", [Crecimiento mensual de ingresos]
)
ORDER BY DimMes[InicioMes]
'@

$sqlMes = @'
WITH ventas AS (
 SELECT t.Mes, SUM(v.Total) Ventas
 FROM dbo.FactVentas v JOIN dbo.DimTiempo t ON v.TiempoKey=t.TiempoKey
 GROUP BY t.Mes
), financiero AS (
 SELECT t.Mes, f.Ingresos
 FROM dbo.FactFinanzasMensual f JOIN dbo.DimTiempo t ON f.TiempoKey=t.TiempoKey
), anterior AS (
 SELECT v.Mes, v.Ventas, f.Ingresos,
   LAG(v.Ventas) OVER(ORDER BY v.Mes) VentasAnterior, LAG(f.Ingresos) OVER(ORDER BY v.Mes) IngresosAnterior
 FROM ventas v JOIN financiero f ON v.Mes=f.Mes
)
SELECT Mes, Ventas, Ingresos,
 (Ventas-VentasAnterior)*1.0/NULLIF(VentasAnterior,0) CrecimientoVentas,
 (Ingresos-IngresosAnterior)*1.0/NULLIF(IngresosAnterior,0) CrecimientoIngresos
FROM anterior ORDER BY Mes;
'@

$daxCategoria = @'
EVALUATE SUMMARIZECOLUMNS(
 DimCliente[Segmento], DimProducto[Categoria], "Ventas", [Ventas por segmento y categoría]
)
'@

$sqlCategoria = @'
SELECT c.Segmento, p.Categoria, SUM(v.Total) Ventas
FROM dbo.FactVentas v
JOIN dbo.DimCliente c ON v.ClienteKey=c.ClienteKey
JOIN dbo.DimProducto p ON v.ProductoKey=p.ProductoKey
GROUP BY c.Segmento, p.Categoria;
'@

$modelo = [Microsoft.AnalysisServices.AdomdClient.AdomdConnection]::new("Data Source=localhost:$Puerto")
$almacen = [System.Data.SqlClient.SqlConnection]::new("Data Source=$ServidorSQL;Initial Catalog=DW_AndinaRetailCorp;Integrated Security=SSPI;TrustServerCertificate=True")
try {
    $modelo.Open()
    $almacen.Open()
    $reales = (Leer-Resultados $modelo $dax).Filas[0]
    $esperados = (Leer-Resultados $almacen $sql).Filas[0]
    foreach ($propiedad in $esperados.PSObject.Properties) {
        Confirmar-Cifra $reales.("[" + $propiedad.Name + "]") $propiedad.Value $propiedad.Name
    }
    Confirmar-Cifra $reales.'[FinanzasAlFiltrarCanal]' $esperados.Ingresos 'Canal no altera ingresos contables'
    Confirmar-Cifra $reales.'[VisitasConFiltroEnero]' $esperados.Visitas 'Mes no filtra la actividad web anual'
    Confirmar-Cifra $reales.'[ClienteCluster]' $esperados.Clientes 'Asignación de clientes sin duplicación'
    if ($null -ne $reales.'[CrecimientoIngresosEnero]' -or $null -ne $reales.'[CrecimientoVentasEnero]') {
        throw 'Enero debe dejar el crecimiento vacío si no existe el mes anterior.'
    }
    $meses = (Leer-Resultados $modelo $daxMes).Filas
    $mesesSQL = (Leer-Resultados $almacen $sqlMes).Filas
    if ($meses.Count -ne 12 -or $mesesSQL.Count -ne 12) { throw 'Se esperaban 12 meses.' }
    for ($i = 0; $i -lt $meses.Count; $i++) {
        if ($meses[$i].'DimMes[InicioMes]'.Month -ne $mesesSQL[$i].Mes) {
            throw "Orden mensual inconsistente en el mes $($mesesSQL[$i].Mes)."
        }
        foreach ($metrica in 'Ventas','Ingresos','CrecimientoVentas','CrecimientoIngresos') {
            $valor = $meses[$i].("[" + $metrica + "]")
            $base = $mesesSQL[$i].$metrica
            if (($null -eq $valor) -ne ($null -eq $base)) { throw "Mes $i. Ausencia inconsistente en $metrica." }
            if ($null -ne $base) { Confirmar-Cifra $valor $base "$metrica en mes $($i+1)" }
        }
    }
    $agrupadas = (Leer-Resultados $modelo $daxCategoria).Filas
    $agrupadasSQL = (Leer-Resultados $almacen $sqlCategoria).Filas
    if ($agrupadas.Count -ne $agrupadasSQL.Count) { throw 'Hay diferencias en la cantidad de grupos de ventas.' }
    $grupos = @{}
    foreach ($fila in $agrupadasSQL) { $grupos["$($fila.Segmento)|$($fila.Categoria)"] = $fila.Ventas }
    foreach ($fila in $agrupadas) {
        $grupo = "$($fila.'DimCliente[Segmento]')|$($fila.'DimProducto[Categoria]')"
        if (-not $grupos.ContainsKey($grupo)) { throw "Grupo sin contrapartida SQL: $grupo." }
        Confirmar-Cifra $fila.'[Ventas]' $grupos[$grupo] "Ventas para $grupo"
    }
    $resultado = [ordered]@{
        Estado = 'Conciliado con SQL Server'; Servidor = $ServidorSQL; PowerBI = $reales; SQL = $esperados
        CrecimientosMensuales = $meses; VentasPorSegmentoCategoria = $agrupadas
    }
    $resultado | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $Salida -Encoding utf8
    $resultado | ConvertTo-Json -Depth 5
}
finally {
    $modelo.Dispose()
    $almacen.Dispose()
}
