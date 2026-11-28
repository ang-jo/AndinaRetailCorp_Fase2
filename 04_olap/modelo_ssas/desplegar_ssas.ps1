#Requires -Version 5.1
[CmdletBinding()]
param(
    [string]$ServidorSSAS = '.\SSAS2022',
    [string]$ServidorSQL = '.\SQLEXPRESS',
    [string]$BibliotecasAMO = 'C:\Program Files\Microsoft SQL Server Management Studio 22\Release\Common7\IDE',
    [string]$CuentaServicioSSAS = 'NT AUTHORITY\NETWORK SERVICE',
    [switch]$ConfigurarLectura,
    [string]$ExportarXmla
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
foreach ($name in 'Microsoft.AnalysisServices.Core', 'Microsoft.AnalysisServices') {
    [Reflection.Assembly]::LoadFrom((Join-Path $BibliotecasAMO "$name.dll")) | Out-Null
}

$sql = [System.Data.SqlClient.SqlConnection]::new("Data Source=$ServidorSQL;Initial Catalog=DW_AndinaRetailCorp;Integrated Security=SSPI;TrustServerCertificate=True")
$server = [Microsoft.AnalysisServices.Server]::new()
try {
    $server.Connect($ServidorSSAS)
    if ($server.ServerMode -ne 'Multidimensional') {
        throw "La instancia $ServidorSSAS requiere modo Multidimensional."
    }
    $sql.Open()
    $install = Get-Content (Join-Path $PSScriptRoot 'crear_vistas_ssas.sql') -Raw -Encoding UTF8
    foreach ($batch in ($install -split '(?im)^\s*GO\s*$')) {
        if ($batch.Trim()) {
            $cmd = $sql.CreateCommand()
            $cmd.CommandText = $batch
            [void]$cmd.ExecuteNonQuery()
        }
    }
    if ($ConfigurarLectura) {
        $quoted = '[' + $CuentaServicioSSAS.Replace(']', ']]') + ']'
        $value = "N'" + $CuentaServicioSSAS.Replace("'", "''") + "'"
        $cmd = $sql.CreateCommand()
        $cmd.CommandText = @"
USE master;
IF SUSER_ID($value) IS NULL CREATE LOGIN $quoted FROM WINDOWS;
USE DW_AndinaRetailCorp;
IF USER_ID($value) IS NULL CREATE USER $quoted FOR LOGIN $quoted;
IF DATABASE_PRINCIPAL_ID(N'rol_LecturaAndinaSSAS') IS NULL CREATE ROLE rol_LecturaAndinaSSAS;
IF IS_ROLEMEMBER(N'rol_LecturaAndinaSSAS', $value) <> 1
    ALTER ROLE rol_LecturaAndinaSSAS ADD MEMBER $quoted;
GRANT SELECT ON dbo.v_ssas_Tiempo TO rol_LecturaAndinaSSAS;
GRANT SELECT ON dbo.DimCliente TO rol_LecturaAndinaSSAS;
GRANT SELECT ON dbo.DimProducto TO rol_LecturaAndinaSSAS;
GRANT SELECT ON dbo.DimCanal TO rol_LecturaAndinaSSAS;
GRANT SELECT ON dbo.DimVendedor TO rol_LecturaAndinaSSAS;
GRANT SELECT ON dbo.DimRegion TO rol_LecturaAndinaSSAS;
GRANT SELECT ON dbo.FactVentas TO rol_LecturaAndinaSSAS;
GRANT SELECT ON dbo.v_ssas_Finanzas TO rol_LecturaAndinaSSAS;
GRANT SELECT ON dbo.v_ssas_Web TO rol_LecturaAndinaSSAS;
"@
        [void]$cmd.ExecuteNonQuery()
    }

    $catalog = 'OLAP_AndinaRetailCorp'
    $db = [Microsoft.AnalysisServices.Database]::new($catalog, $catalog)
    $db.Language = 3082
    $db.Description = 'Constelación de ventas, finanzas y actividad web. Andina Retail Corp, ejercicio 2024.'
    $source = [Microsoft.AnalysisServices.RelationalDataSource]::new('DW Andina Retail', 'AndinaSQL')
    $source.ConnectionString = "Provider=MSOLEDBSQL;Data Source=$ServidorSQL;Initial Catalog=DW_AndinaRetailCorp;Integrated Security=SSPI;TrustServerCertificate=True"
    $source.ImpersonationInfo = [Microsoft.AnalysisServices.ImpersonationInfo]::new('ImpersonateServiceAccount')
    [void]$db.DataSources.Add($source)

    $dsv = $db.DataSourceViews.Add('Constelacion Andina', 'AndinaDSV')
    $dsv.DataSourceID = $source.ID
    $schema = [System.Data.DataSet]::new('AndinaDSV')
    $physical = [ordered]@{
        Tiempo = 'v_ssas_Tiempo'; Cliente = 'DimCliente'; Producto = 'DimProducto'
        Canal = 'DimCanal'; Vendedor = 'DimVendedor'; Region = 'DimRegion'
        Ventas = 'FactVentas'; Finanzas = 'v_ssas_Finanzas'; Web = 'v_ssas_Web'
    }
    $primary = @{
        Tiempo = 'TiempoKey'; Cliente = 'ClienteKey'; Producto = 'ProductoKey'
        Canal = 'CanalKey'; Vendedor = 'VendedorKey'; Region = 'RegionKey'
        Ventas = 'VentaKey'; Finanzas = 'FinanzasKey'; Web = 'ActividadKey'
    }
    foreach ($alias in $physical.Keys) {
        $tableName = $physical[$alias]
        $table = [System.Data.DataTable]::new($alias)
        $adapter = [System.Data.SqlClient.SqlDataAdapter]::new("SELECT * FROM dbo.[$tableName]", $sql)
        [void]$adapter.FillSchema($table, [System.Data.SchemaType]::Source)
        $table.PrimaryKey = @($table.Columns[$primary[$alias]])
        $table.ExtendedProperties['DbSchemaName'] = 'dbo'
        $table.ExtendedProperties['DbTableName'] = $tableName
        $table.ExtendedProperties['FriendlyName'] = $tableName
        $table.ExtendedProperties['TableType'] = if ($tableName.StartsWith('v_')) { 'View' } else { 'Table' }
        [void]$schema.Tables.Add($table)
        $adapter.Dispose()
    }
    foreach ($rel in @(
        'Tiempo:Ventas:TiempoKey', 'Cliente:Ventas:ClienteKey', 'Producto:Ventas:ProductoKey',
        'Canal:Ventas:CanalKey', 'Vendedor:Ventas:VendedorKey', 'Region:Ventas:RegionKey',
        'Tiempo:Finanzas:TiempoKey', 'Tiempo:Web:TiempoKey', 'Cliente:Web:ClienteKey',
        'Region:Web:RegionKey', 'Region:Cliente:RegionResidenciaKey'
    )) {
        $parent, $child, $fk = $rel.Split(':')
        $relationName = "FK_${child}_${parent}"
        [void]$schema.Relations.Add($relationName, $schema.Tables[$parent].Columns[$primary[$parent]],
            $schema.Tables[$child].Columns[$fk], $false)
    }
    $dsv.Schema = $schema

    function New-ItemBinding([string]$Table, [string]$Column, [string]$ForceType) {
        $field = $schema.Tables[$Table].Columns[$Column]
        if ($null -eq $field) { throw "Columna ausente: $Table.$Column" }
        $kind = $ForceType
        if (!$kind) {
            $kind = switch ($field.DataType.Name) {
                'Int32' { 'Integer' }
                'Int64' { 'BigInt' }
                'Int16' { 'SmallInt' }
                'Byte' { 'UnsignedTinyInt' }
                'Decimal' { 'Currency' }
                'DateTime' { 'Date' }
                'String' { 'WChar' }
                default { throw "Tipo de dato no asignado: $($field.DataType.Name)" }
            }
        }
        $sourceType = [System.Data.OleDb.OleDbType]$kind
        $size = if ($kind -eq 'WChar') { if ($field.MaxLength -gt 0) { $field.MaxLength } else { 255 } } else { 0 }
        $binding = [Microsoft.AnalysisServices.DataItem]::new($Table, $Column, $sourceType, $size)
        return $binding
    }

    function Add-Dimension($Table, $Name, $Attributes, $Relationships, $HierarchyName, $Levels) {
        $dimension = $db.Dimensions.Add($Name, $Table)
        $dimension.Source = [Microsoft.AnalysisServices.DataSourceViewBinding]::new($dsv.ID)
        if ($Table -eq 'Tiempo') { $dimension.Type = 'Time' }
        foreach ($spec in $Attributes) {
            $id, $label, $key, $caption, $usage = $spec.Split('|')
            $attribute = $dimension.Attributes.Add($label, $id)
            [void]$attribute.KeyColumns.Add((New-ItemBinding $Table $key))
            if ($caption) { $attribute.NameColumn = New-ItemBinding $Table $caption }
            $attribute.OrderBy = 'Key'
            if ($usage -eq 'Key') { $attribute.Usage = 'Key' }
        }
        $keyAttribute = $dimension.Attributes | Where-Object Usage -eq 'Key' | Select-Object -First 1
        foreach ($relation in $Relationships) {
            $child, $parent = $relation.Split(':')
            if ($child -ne $keyAttribute.ID -and $keyAttribute.AttributeRelationships.Contains($parent)) {
                $keyAttribute.AttributeRelationships.Remove($parent)
            }
            if (!$dimension.Attributes[$child].AttributeRelationships.Contains($parent)) {
                $ar = $dimension.Attributes[$child].AttributeRelationships.Add($parent)
                $ar.RelationshipType = if ($Table -eq 'Tiempo') { 'Rigid' } else { 'Flexible' }
            }
        }
        if ($HierarchyName) {
            $hierarchy = $dimension.Hierarchies.Add($HierarchyName, $HierarchyName)
            foreach ($id in $Levels) {
                $level = $hierarchy.Levels.Add($dimension.Attributes[$id].Name, $id)
                $level.SourceAttributeID = $id
            }
        }
    }

    Add-Dimension 'Tiempo' 'Tiempo' @(
        'Dia|Dia|TiempoKey|FechaISO|Key', 'Mes|Mes|MesKey|EtiquetaMes|',
        'Trimestre|Trimestre|TrimestreKey|EtiquetaTrimestre|',
        'Semestre|Semestre|SemestreKey|EtiquetaSemestre|', 'Anio|Anio|Anio||'
    ) @('Dia:Mes','Mes:Trimestre','Trimestre:Semestre','Semestre:Anio') 'Calendario' @('Anio','Semestre','Trimestre','Mes','Dia')
    Add-Dimension 'Cliente' 'Cliente' @(
        'Cliente|Cliente|ClienteKey|Nombre|Key','Segmento|Segmento|Segmento||',
        'ClienteID|Cliente ID|ClienteID||'
    ) @('Cliente:Segmento','Cliente:ClienteID') 'Segmento cliente' @('Segmento','Cliente')
    Add-Dimension 'Producto' 'Producto' @(
        'Producto|Producto|ProductoKey|NombreProducto|Key','Categoria|Categoria|Categoria||'
    ) @('Producto:Categoria') 'Categoria producto' @('Categoria','Producto')
    Add-Dimension 'Canal' 'Canal' @('Canal|Canal|CanalKey|NombreCanal|Key') @() '' @()
    Add-Dimension 'Vendedor' 'Vendedor' @('Equipo|Equipo|VendedorKey|NombreEquipo|Key') @() '' @()
    Add-Dimension 'Region' 'Region' @('Region|Region|RegionKey|NombreRegion|Key') @() '' @()

    $cube = $db.Cubes.Add('Andina Retail', 'AndinaRetail')
    $cube.Source = [Microsoft.AnalysisServices.DataSourceViewBinding]::new($dsv.ID)
    $cube.StorageMode = 'Molap'
    $cube.DefaultMeasure = '[Measures].[Ventas]'
    foreach ($dim in 'Tiempo','Cliente','Producto','Canal','Vendedor') { [void]$cube.Dimensions.Add($dim, $dim, $dim) }
    [void]$cube.Dimensions.Add('Region','Region venta','RegionVenta')
    [void]$cube.Dimensions.Add('Region','Region residencia','RegionResidencia')

    function Add-FactGroup($Id, $Name, $MeasureSpecs, $Mappings) {
        $group = $cube.MeasureGroups.Add($Name, $Id)
        $group.StorageMode = 'Molap'
        $group.IgnoreUnrelatedDimensions = $false
        foreach ($spec in $MeasureSpecs) {
            $label, $column, $format, $aggregate = $spec.Split('|')
            $measure = $group.Measures.Add($label)
            $measure.AggregateFunction = $aggregate
            $measure.FormatString = $format
            $measure.Source = New-ItemBinding $Id $column
        }
        foreach ($relation in $Mappings) {
            $role, $attribute, $column = $relation.Split(':')
            $link = [Microsoft.AnalysisServices.RegularMeasureGroupDimension]::new($role)
            [void]$group.Dimensions.Add($link)
            $grain = $link.Attributes.Add($attribute)
            $grain.Type = 'Granularity'
            [void]$grain.KeyColumns.Add((New-ItemBinding $Id $column))
        }
        $partition = $group.Partitions.Add("$Name 2024", "${Id}2024")
        $partition.StorageMode = 'Molap'
        $partition.Source = [Microsoft.AnalysisServices.QueryBinding]::new($source.ID, "SELECT * FROM dbo.[$($physical[$Id])]")
    }

    Add-FactGroup 'Ventas' 'Ventas' @(
        'Ventas|Total|$#,##0.00|Sum', 'Ordenes|VentaKey|#,##0|Count', 'Unidades|Cantidad|#,##0|Sum'
    ) @('Tiempo:Dia:TiempoKey','Cliente:Cliente:ClienteKey','Producto:Producto:ProductoKey',
        'Canal:Canal:CanalKey','Vendedor:Equipo:VendedorKey','RegionVenta:Region:RegionKey')
    Add-FactGroup 'Finanzas' 'Finanzas' @(
        'Ingresos|Ingresos|$#,##0.00|Sum','Costo de ventas|CostoVentas|$#,##0.00|Sum',
        'Gastos operativos|GastosOperativos|$#,##0.00|Sum','Utilidad neta|UtilidadNeta|$#,##0.00|Sum',
        'Flujo de caja|FlujoCaja|$#,##0.00|Sum','Inversiones|InversionesRealizadas|$#,##0.00|Sum'
    ) @('Tiempo:Mes:MesKey')
    Add-FactGroup 'Web' 'Actividad Web' @(
        'Visitas web|VisitasWeb|#,##0|Sum','Conversiones web|ConversionesWeb|#,##0|Sum',
        'Registros web|ActividadKey|#,##0|Count'
    ) @('Tiempo:Anio:Anio','Cliente:Cliente:ClienteKey','RegionResidencia:Region:RegionKey')

    $mdx = $cube.MdxScripts.Add('Calculos Andina', 'CalculosAndina')
    $mdx.DefaultScript = $true
    $scriptText = Get-Content (Join-Path $PSScriptRoot 'calculos.mdx') -Raw -Encoding UTF8
    [void]$mdx.Commands.Add([Microsoft.AnalysisServices.Command]::new($scriptText))
    foreach ($spec in @(
        'Margen bruto|Margen bruto|0.42|Finanzas', 'Margen neto|Margen neto|0.27|Finanzas',
        'ROI|ROI|1.10|Finanzas', 'Conversion web|Conversion web|0.10|Web',
        'Ticket promedio|Ticket promedio|850|Ventas', 'Crecimiento ventas|Crecimiento ventas mensual|0.05|Ventas',
        'Crecimiento ingresos|Crecimiento ingresos mensual|0.05|Finanzas'
    )) {
        $label, $measure, $goal, $groupId = $spec.Split('|')
        $kpi = $cube.Kpis.Add($label)
        $kpi.Value = "[Measures].[$measure]"
        $kpi.Goal = $goal
        $kpi.Status = "CASE WHEN ISEMPTY([Measures].[$measure]) THEN NULL WHEN [Measures].[$measure] >= $goal THEN 1 WHEN [Measures].[$measure] >= $goal * 0.95 THEN 0 ELSE -1 END"
        $kpi.StatusGraphic = 'Traffic Light'
        $kpi.AssociatedMeasureGroupID = $groupId
        $kpi.Description = 'Meta académica propuesta para seguimiento.'
    }

    $settings = [System.Xml.XmlWriterSettings]::new()
    $settings.Indent = $true
    $settings.OmitXmlDeclaration = $true
    $builder = [System.Text.StringBuilder]::new()
    $writer = [System.Xml.XmlWriter]::Create($builder, $settings)
    try { [Microsoft.AnalysisServices.Scripter]::WriteAlter($writer, $db, $true, $true) }
    finally { $writer.Dispose() }
    $xmla = $builder.ToString()
    if ($ExportarXmla) {
        $target = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($ExportarXmla)
        [IO.File]::WriteAllText($target, $xmla, [Text.UTF8Encoding]::new($false))
    }
    $reply = $server.Execute($xmla)
    foreach ($item in $reply) {
        foreach ($msg in $item.Messages) {
            if ($msg -is [Microsoft.AnalysisServices.XmlaError]) { throw $msg.Description }
            Write-Warning $msg.Description
        }
    }
    $server.Refresh()
    $db = $server.Databases.GetByName($catalog)
    $db.Process('ProcessFull')
    $db.Refresh()
    $loadedCube = $db.Cubes['AndinaRetail']
    Write-Host "Origen SQL      $ServidorSQL / DW_AndinaRetailCorp"
    Write-Host "Servidor OLAP   $($server.Name) / $($server.Version) / $($server.ServerMode)"
    Write-Host "Base de datos   $($db.Name)"
    Write-Host "Cubo            $($loadedCube.Name) / $($loadedCube.State)"
    Write-Host "Procesado UTC   $($loadedCube.LastProcessed.ToUniversalTime().ToString('yyyy-MM-dd HH:mm:ss'))"
    $loadedCube.MeasureGroups | Select-Object Name, State, StorageMode, LastProcessed | Format-Table -AutoSize
} finally {
    $sql.Dispose()
    if ($server.Connected) { $server.Disconnect() }
}
