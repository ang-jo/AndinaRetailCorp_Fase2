[CmdletBinding()]
param([string]$Servidor = '.\SQLEXPRESS')
$ErrorActionPreference = 'Stop'
$scripts = @(
    '01_crear_database.sql', '02_staging.sql', '03_dimensiones.sql', '04_hechos.sql',
    '04b_indices.sql', '05_procedimientos.sql', '05b_vistas_analiticas.sql'
)
foreach ($script in $scripts) {
    & sqlcmd -S $Servidor -E -C -b -i (Join-Path $PSScriptRoot $script) -f 65001 -W
    if ($LASTEXITCODE -ne 0) { throw "No se pudo aplicar $script." }
}
