#Requires -Version 5.1
[CmdletBinding()]
param(
    [string]$ServidorSSAS = '.\SSAS2022',
    [string]$BibliotecasAMO = 'C:\Program Files\Microsoft SQL Server Management Studio 22\Release\Common7\IDE'
)
$ErrorActionPreference = 'Stop'
$evidence = Join-Path (Split-Path $PSScriptRoot -Parent) '08_evidencias'
$capture = Join-Path $evidence 'Capturar-Ventana.ps1'
$conhost = Join-Path $env:SystemRoot 'System32\conhost.exe'
$powershell = Join-Path $PSHOME 'powershell.exe'
$tasks = @(
    @('Vista','Origen','001_origen_datos_dsv.png'),
    @('Vista','Cubo','002_diseno_cubo.png'),
    @('Vista','Dimensiones','003_dimensiones_jerarquias.png'),
    @('Vista','Grupos','004_grupos_medidas.png'),
    @('Vista','Procesamiento','005_procesamiento_molap.png'),
    @('Consulta','02_drill_down_mensual','006_ejecucion_mdx_ventas.png'),
    @('Consulta','07_rentabilidad_mensual','007_mdx_rentabilidad.png'),
    @('Consulta','09_validar_granularidad','008_validacion_granos_mdx.png')
)
foreach ($task in $tasks) {
    $flag, $value, $name = $task
    $script = if ($flag -eq 'Vista') { 'inspeccionar_ssas.ps1' } else { 'ejecutar_mdx.ps1' }
    $source = Join-Path $PSScriptRoot $script
    $args = "`"$powershell`" -NoLogo -NoProfile -ExecutionPolicy Bypass -File `"$source`" -$flag $value -ServidorSSAS `"$ServidorSSAS`" -BibliotecasAMO `"$BibliotecasAMO`" -Esperar"
    $hostProc = Start-Process -FilePath $conhost -ArgumentList $args -PassThru
    $childProc = $null
    try {
        for ($attempt = 0; $attempt -lt 30; $attempt++) {
            Start-Sleep -Milliseconds 175
            $child = Get-CimInstance Win32_Process -Filter "ParentProcessId = $($hostProc.Id) AND Name = 'powershell.exe'" |
                Select-Object -First 1
            if ($child) {
                $childProc = Get-Process -Id $child.ProcessId -ErrorAction SilentlyContinue
                if ($childProc -and $childProc.MainWindowHandle -ne 0) { break }
            }
        }
        if (!$childProc -or $childProc.MainWindowHandle -eq 0) { throw "No se abrió la consola para $value." }
        Start-Sleep -Milliseconds 2000
        & $capture -IdProceso $childProc.Id -Destino (Join-Path $evidence "06_olap_ssas/$name")
    } finally {
        if ($childProc -and !$childProc.HasExited) { Stop-Process -Id $childProc.Id }
    }
}
