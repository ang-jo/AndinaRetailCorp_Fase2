[CmdletBinding()]
param(
    [ValidateSet('Control','Datos','Conexiones','Ejecucion','Todo')]
    [string]$Vista = 'Todo',
    [ValidateSet('Completo','Compatible','Ambos')]
    [string]$Variante = 'Ambos',
    [ValidateSet('Todos','Clientes','Ventas','Finanzas')]
    [string]$Flujo = 'Todos'
)
$ErrorActionPreference = 'Stop'
$dts = 'www.microsoft.com/SqlServer/Dts'
$sqlTask = 'www.microsoft.com/sqlserver/dts/tasks/sqltask'

function Nombre-Ruta([string]$Ruta) {
    $nombre = ($Ruta -split '\\')[-1]
    $nombre -replace '\.(Inputs|Outputs)\[.*\]$', ''
}

function Mostrar-Paquete([string]$Archivo) {
    $ruta = Join-Path $PSScriptRoot $Archivo
    [xml]$xml = Get-Content -LiteralPath $ruta -Raw -Encoding UTF8
    $ns = [System.Xml.XmlNamespaceManager]::new($xml.NameTable)
    $ns.AddNamespace('dts', $dts)
    $ns.AddNamespace('sql', $sqlTask)
    $paquete = $xml.DocumentElement
    $tareas = $paquete.SelectNodes('dts:Executables/dts:Executable', $ns) |
        Sort-Object { $_.GetAttribute('ObjectName', $dts) }
    $version = $paquete.GetAttribute('LastModifiedProductVersion', $dts)
    "INSPECCIÓN DEL PAQUETE REAL   $Archivo"
    "Formato serializado por SSIS $version"
    ''

    if ($Vista -in 'Control','Todo') {
        'CONTROL FLOW  /  tareas y precedencia por éxito'
        foreach ($tarea in $tareas) {
            $tipo = $tarea.GetAttribute('CreationName', $dts)
            "  $($tarea.GetAttribute('ObjectName', $dts)) [$tipo]"
            $consulta = $tarea.SelectSingleNode('dts:ObjectData/sql:SqlTaskData', $ns)
            if ($consulta -and $tipo -eq 'Microsoft.ExecuteSQLTask') {
                $sentencia = $consulta.GetAttribute('SqlStatementSource', $sqlTask)
                if ($sentencia.StartsWith('EXEC ')) { "    $sentencia" }
            }
        }
        ''
        $precedencias = $paquete.SelectNodes('dts:PrecedenceConstraints/dts:PrecedenceConstraint', $ns) |
            Sort-Object { $_.GetAttribute('From', $dts) }
        foreach ($p in $precedencias) {
            "  $(Nombre-Ruta $p.GetAttribute('From',$dts)) -> $(Nombre-Ruta $p.GetAttribute('To',$dts))"
        }
        ''
    }

    if ($Vista -in 'Conexiones','Todo') {
        'CONEXIONES  /  parámetros del paquete y asignaciones de origen y destino'
        foreach ($cm in $paquete.SelectNodes('dts:ConnectionManagers/dts:ConnectionManager', $ns)) {
            $objeto = $cm.SelectSingleNode('dts:ObjectData/dts:ConnectionManager', $ns)
            $cadena = $objeto.GetAttribute('ConnectionString', $dts) -replace '(?i)(Password|Pwd)=[^;]*', '$1=[oculta]'
            "  $($cm.GetAttribute('ObjectName', $dts)) [$($cm.GetAttribute('CreationName', $dts))]"
            "    $cadena"
        }
        foreach ($tarea in $tareas) {
            foreach ($comp in $tarea.SelectNodes('dts:ObjectData/pipeline/components/component', $ns)) {
                $fila = $comp.SelectSingleNode("properties/property[@name='OpenRowset']")
                if ($fila) { "  $($comp.GetAttribute('name')) -> $($fila.InnerText)" }
            }
        }
        ''
    }

    if ($Vista -in 'Datos','Todo') {
        foreach ($tarea in $tareas) {
            $nombre = $tarea.GetAttribute('ObjectName', $dts)
            $pipeline = $tarea.SelectSingleNode('dts:ObjectData/pipeline', $ns)
            if (-not $pipeline -or ($Flujo -ne 'Todos' -and $nombre -notlike "*$Flujo*")) { continue }
            "DATA FLOW  /  $nombre"
            foreach ($comp in $pipeline.SelectNodes('components/component')) {
                "  $($comp.GetAttribute('name')) [$($comp.GetAttribute('componentClassID'))]"
                foreach ($p in $comp.SelectNodes(".//property[@name='FriendlyExpression' or @name='JoinToReferenceColumn']")) {
                    if ($p.InnerText) { "    $($p.InnerText)" }
                }
                if ($comp.GetAttribute('componentClassID') -like '*Lookup*') {
                    $ref = $comp.SelectSingleNode("properties/property[@name='SqlCommand']")
                    "    $($ref.InnerText)"
                }
            }
            foreach ($camino in $pipeline.SelectNodes('paths/path')) {
                "  $(Nombre-Ruta $camino.GetAttribute('startId')) -> $(Nombre-Ruta $camino.GetAttribute('endId'))"
            }
            ''
        }
    }
}

if ($Vista -ne 'Ejecucion') {
    if ($Variante -in 'Completo','Ambos') { Mostrar-Paquete 'Andina_Excel_a_DW.dtsx' }
    if ($Variante -in 'Compatible','Ambos') { Mostrar-Paquete 'Andina_Excel_a_DW_compatible.dtsx' }
}
if ($Vista -in 'Ejecucion','Todo') {
    'EJECUCIÓN REAL  /  extractos de las bitácoras nativas de DTExec'
    $logs = @('ssis_primera_ejecucion.log')
    if ($Variante -in 'Completo','Ambos') { $logs += 'ssis_completo_dtexec_170.log' }
    if ($Variante -in 'Compatible','Ambos') { $logs += 'ssis_compatible_dtexec_170.log' }
    foreach ($log in $logs) {
        ''
        "Archivo  $log"
        $ruta = Join-Path (Split-Path $PSScriptRoot) "logs\$log"
        Get-Content -LiteralPath $ruta |
            Where-Object { $_ -match 'Version |Started:|Finished:|Elapsed:|wrote \d+ rows|DTSER_|0xC0000033|0xC000F427|evaluation period|install Standard Edition' } |
            ForEach-Object { "  $($_.Trim())" }
    }
}
