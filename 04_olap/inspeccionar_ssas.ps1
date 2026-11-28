#Requires -Version 5.1
[CmdletBinding()]
param(
    [string]$ServidorSSAS = '.\SSAS2022',
    [string]$BibliotecasAMO = 'C:\Program Files\Microsoft SQL Server Management Studio 22\Release\Common7\IDE',
    [ValidateSet('Origen','Cubo','Dimensiones','Grupos','Procesamiento')]
    [string]$Vista = 'Cubo',
    [switch]$Esperar
)
$ErrorActionPreference = 'Stop'
if ($Esperar) {
    $Host.UI.RawUI.WindowTitle = 'Andina Retail - SQL Server Analysis Services'
    & "$env:SystemRoot\System32\mode.com" con cols=140 lines=43 | Out-Null
}
foreach ($name in 'Microsoft.AnalysisServices.Core','Microsoft.AnalysisServices') {
    [Reflection.Assembly]::LoadFrom((Join-Path $BibliotecasAMO "$name.dll")) | Out-Null
}
$server = [Microsoft.AnalysisServices.Server]::new()
try {
    $server.Connect($ServidorSSAS)
    $db = $server.Databases.GetByName('OLAP_AndinaRetailCorp')
    $cube = $db.Cubes.GetByName('Andina Retail')
    Write-Host "SQL Server Analysis Services | $($server.Name) | versión $($server.Version)"
    Write-Host "Catálogo $($db.Name) | $($cube.Name) | $Vista"
    switch ($Vista) {
        Origen {
            foreach ($source in $db.DataSources) {
                $source | Select-Object ID, Name, ConnectionString,
                    @{n='Impersonacion';e={$_.ImpersonationInfo.ImpersonationMode}} | Format-List
            }
            foreach ($dsv in $db.DataSourceViews) {
                Write-Host "Data Source View  $($dsv.Name) [$($dsv.DataSourceID)]"
                $dsv.Schema.Tables | Select-Object TableName,
                    @{n='Objeto relacional';e={$_.ExtendedProperties['DbTableName']}} | Format-Table -AutoSize
            }
        }
        Cubo {
            $cube | Select-Object Name, ID, Source, StorageMode, DefaultMeasure, State | Format-List
            $cube.Dimensions | Select-Object Name, DimensionID | Format-Table -AutoSize
            $cube.Kpis | Select-Object Name, AssociatedMeasureGroupID, Value, Goal | Format-Table -AutoSize
        }
        Dimensiones {
            $db.Dimensions | Select-Object Name, Type, State,
                @{n='Jerarquias';e={($_.Hierarchies.Name -join ', ')}},
                @{n='Atributos';e={($_.Attributes.Name -join ', ')}} | Format-Table -AutoSize
            foreach ($dimension in $db.Dimensions) {
                foreach ($hierarchy in $dimension.Hierarchies) {
                    Write-Host "$($dimension.Name) / $($hierarchy.Name): $($hierarchy.Levels.Name -join ' > ')"
                }
            }
        }
        Grupos {
            foreach ($group in $cube.MeasureGroups) {
                Write-Host "`n$($group.Name) | $($group.StorageMode) | $($group.Partitions.Name) | $($group.State)"
                $group.Measures | Select-Object Name, AggregateFunction | Format-Table -AutoSize
                $group.Dimensions | Select-Object @{n='Rol';e={$_.CubeDimension.Name}},
                    @{n='Granularidad';e={($_.Attributes | Where-Object Type -eq 'Granularity').Attribute.Name}} |
                    Format-Table -AutoSize
            }
        }
        Procesamiento {
            $db, $cube | Select-Object Name, State, LastProcessed | Format-Table -AutoSize
            $cube.MeasureGroups | Select-Object Name, State, StorageMode, LastProcessed | Format-Table -AutoSize
            $cube.MeasureGroups.Partitions | Select-Object Name, State, LastProcessed | Format-Table -AutoSize
        }
    }
} finally {
    if ($server.Connected) { $server.Disconnect() }
}
if ($Esperar) { [void](Read-Host 'Presione Intro para cerrar') }
