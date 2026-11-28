#Requires -Version 5.1
[CmdletBinding()]
param(
    [ValidateSet('Todas','Control','Ventas','Finanzas','Conexiones','Ejecucion','Conciliacion','SCD2')]
    [string]$Vista = 'Todas',
    [string]$Python = 'python',
    [string]$Servidor = '.\SQLEXPRESS',
    [switch]$Mostrar
)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
$captures = [ordered]@{
    Control = '03_etl_ssis/011_inspeccion_control_flow.png'
    Ventas = '03_etl_ssis/012_inspeccion_data_flow_ventas.png'
    Finanzas = '03_etl_ssis/013_inspeccion_data_flow_finanzas.png'
    Conexiones = '03_etl_ssis/014_inspeccion_origenes_y_destinos.png'
    Ejecucion = '03_etl_ssis/015_bitacora_dtexec.png'
    Conciliacion = '09_pruebas_finales/001_conciliacion_integrada.png'
    SCD2 = '09_pruebas_finales/002_historial_scd2.png'
}
if ($Mostrar) {
    $Host.UI.RawUI.WindowTitle = "Andina Retail - $Vista"
    & "$env:SystemRoot\System32\mode.com" con cols=147 lines=43 | Out-Null
    $inspeccionar = Join-Path $root '03_etl/ssis/inspeccionar_ssis.ps1'
    switch ($Vista) {
        'Control' { & $inspeccionar -Vista Control -Variante Compatible }
        'Ventas' { & $inspeccionar -Vista Datos -Variante Completo -Flujo Ventas }
        'Finanzas' { & $inspeccionar -Vista Datos -Variante Completo -Flujo Finanzas }
        'Conexiones' { & $inspeccionar -Vista Conexiones -Variante Compatible }
        'Ejecucion' { & $inspeccionar -Vista Ejecucion }
        'Conciliacion' {
            Write-Host "PS> python 11_pruebas/validar_conciliacion.py" -ForegroundColor Cyan
            $env:PYTHONIOENCODING = [Console]::OutputEncoding.WebName
            $env:ANDINA_SQL_SERVER = $Servidor
            & $Python (Join-Path $root '11_pruebas/validar_conciliacion.py')
            if ($LASTEXITCODE -ne 0) { throw 'Error en la prueba integrada.' }
        }
        'SCD2' {
            Write-Host "PS> sqlcmd -S $Servidor -E -i 11_pruebas/verificar_scd2.sql" -ForegroundColor Cyan
            & sqlcmd -S $Servidor -E -C -b -f 65001 -W -w 145 -i (Join-Path $root '11_pruebas/verificar_scd2.sql')
            if ($LASTEXITCODE -ne 0) { throw 'Error en la prueba SCD2.' }
        }
    }
    [void](Read-Host 'Presione Intro para cerrar')
    exit 0
}

$kinds = if ($Vista -eq 'Todas') { $captures.Keys } else { @($Vista) }
foreach ($kind in $kinds) {
    $powershell = Join-Path $PSHOME 'powershell.exe'
    $arguments = "`"$powershell`" -NoLogo -NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -Vista $kind -Python `"$Python`" -Servidor `"$Servidor`" -Mostrar"
    $hostProcess = Start-Process -FilePath "$env:SystemRoot\System32\conhost.exe" -ArgumentList $arguments -PassThru
    $window = $null
    try {
        for ($n = 0; $n -lt 36; $n++) {
            Start-Sleep -Milliseconds 175
            $child = Get-CimInstance Win32_Process -Filter "ParentProcessId = $($hostProcess.Id) AND Name = 'powershell.exe'" |
                Select-Object -First 1
            if ($child) {
                $window = Get-Process -Id $child.ProcessId -ErrorAction SilentlyContinue
                if ($window -and $window.MainWindowHandle -ne 0) { break }
            }
        }
        if (!$window -or $window.MainWindowHandle -eq 0) { throw "Consola ausente para $kind." }
        Start-Sleep -Milliseconds 1800
        & (Join-Path $PSScriptRoot 'Capturar-Ventana.ps1') -IdProceso $window.Id -Destino (Join-Path $PSScriptRoot $captures[$kind])
    } finally {
        if ($window -and !$window.HasExited) { Stop-Process -Id $window.Id }
    }
}
