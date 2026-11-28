#Requires -Version 5.1
[CmdletBinding()]
param(
    [string]$ServidorSSAS = '.\SSAS2022',
    [string]$BibliotecasAMO = 'C:\Program Files\Microsoft SQL Server Management Studio 22\Release\Common7\IDE',
    [string]$Consulta = '*',
    [string]$DirectorioSalida,
    [switch]$Esperar
)
$ErrorActionPreference = 'Stop'
if ($Esperar) {
    $Host.UI.RawUI.WindowTitle = 'Andina Retail - MDX ejecutado con ADOMD.NET'
    & "$env:SystemRoot\System32\mode.com" con cols=146 lines=43 | Out-Null
}
foreach ($name in 'Microsoft.AnalysisServices.Core', 'Microsoft.AnalysisServices.AdomdClient') {
    [Reflection.Assembly]::LoadFrom((Join-Path $BibliotecasAMO "$name.dll")) | Out-Null
}
$connection = [Microsoft.AnalysisServices.AdomdClient.AdomdConnection]::new(
    "Data Source=$ServidorSSAS;Initial Catalog=OLAP_AndinaRetailCorp;Integrated Security=SSPI"
)
try {
    $connection.Open()
    $queries = @(Get-ChildItem -LiteralPath (Join-Path $PSScriptRoot 'consultas_mdx') -Filter "$Consulta.mdx" |
        Sort-Object Name)
    if (!$queries) { throw "No se encontraron consultas MDX para $Consulta." }
    if ($DirectorioSalida) { New-Item -ItemType Directory -Force -Path $DirectorioSalida | Out-Null }
    foreach ($file in $queries) {
        $command = $connection.CreateCommand()
        $command.CommandText = Get-Content -LiteralPath $file.FullName -Encoding UTF8 -Raw
        if ($Esperar -and $command.CommandText) { Write-Host $command.CommandText.TrimEnd() -ForegroundColor Cyan }
        $cellset = $command.ExecuteCellSet()
        $measureTitles = @($cellset.Axes[0].Positions | ForEach-Object { $_.Members[0].Caption })
        $data = @()
        $rows = @(if ($cellset.Axes.Count -gt 1) { $cellset.Axes[1].Positions })
        $rowCount = if ($cellset.Axes.Count -gt 1) { $rows.Count } else { 1 }
        for ($row = 0; $row -lt $rowCount; $row++) {
            $record = [ordered]@{ Corte = if ($rows.Count) { ($rows[$row].Members | ForEach-Object Caption) -join ' / ' } else { '2024' } }
            for ($column = 0; $column -lt $measureTitles.Count; $column++) {
                $value = if ($cellset.Axes.Count -gt 1) { $cellset.Cells[$column,$row].Value } else { $cellset.Cells[$column].Value }
                $record[$measureTitles[$column]] = if ($value -isnot [DBNull]) { $value }
            }
            $data += [pscustomobject]$record
        }
        Write-Host "`n$($file.BaseName) | $rowCount fila(s) | $ServidorSSAS"
        if ($measureTitles.Count -gt 8) { $data | Format-List } else { $data | Format-Table -AutoSize }
        if ($DirectorioSalida) {
            $data | Export-Csv -Path (Join-Path $DirectorioSalida "$($file.BaseName).csv") -NoTypeInformation -Encoding UTF8
        }
        $command.Dispose()
    }
} finally {
    $connection.Dispose()
}
if ($Esperar) { [void](Read-Host 'Presione Intro para cerrar') }
