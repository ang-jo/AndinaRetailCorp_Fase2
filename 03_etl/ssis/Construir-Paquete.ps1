#requires -Version 5.1
[CmdletBinding()]
param(
    [Parameter(Mandatory)] [string]$Excel,
    [string]$Servidor = '.\SQLEXPRESS',
    [string]$ProveedorSql = 'MSOLEDBSQL',
    [string]$ProveedorExcel = 'Microsoft.ACE.OLEDB.16.0',
    [switch]$Compatibilidad,
    [string]$Salida
)
$ErrorActionPreference = 'Stop'
if (-not $Salida) {
    $nombre = if ($Compatibilidad) { 'Andina_Excel_a_DW_compatible.dtsx' } else { 'Andina_Excel_a_DW.dtsx' }
    $Salida = Join-Path $PSScriptRoot $nombre
}
if ($PSVersionTable.PSEdition -ne 'Desktop' -or -not [Environment]::Is64BitProcess) {
    throw 'Ejecute este script con Windows PowerShell 5.1 de 64 bits (powershell.exe).'
}
$assemblies = foreach ($assembly in 'ManagedDTS','DTSPipelineWrap','PipelineHost','DTSRuntimeWrap') {
    $name = "Microsoft.SqlServer.$assembly"
    $architecture = if ($assembly -eq 'DTSRuntimeWrap') { 'GAC_64' } else { 'GAC_MSIL' }
    $dll = Join-Path $env:windir "Microsoft.NET\assembly\$architecture\$name\v4.0_16.0.0.0__89845dcd8080cc91\$name.dll"
    if (-not (Test-Path -LiteralPath $dll)) { throw "No se encontró $name de SSIS 2022." }
    [void][Reflection.Assembly]::LoadFrom($dll)
    $dll
}
Add-Type -Path (Join-Path $PSScriptRoot 'AndinaPackageBuilder.cs') -ReferencedAssemblies ($assemblies + 'System.Core.dll')
[AndinaPackageBuilder]::Save(
    (Resolve-Path -LiteralPath $Excel).Path, $Servidor, $ProveedorSql, $ProveedorExcel,
    $Compatibilidad.IsPresent,
    $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Salida)
)
