#Requires -Version 5.1
[CmdletBinding()]
param(
    [string]$Docx,
    [string]$Pdf
)
$ErrorActionPreference = 'Stop'
if (!$Docx) { $Docx = Join-Path $PSScriptRoot 'Informe_Fase2_AndinaRetailCorp.docx' }
if (!$Pdf) { $Pdf = Join-Path $PSScriptRoot 'Informe_Fase2_AndinaRetailCorp.pdf' }
$src = (Resolve-Path -LiteralPath $Docx).Path
$dst = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Pdf)
$word = New-Object -ComObject Word.Application
try {
    $word.Visible = $false
    $word.DisplayAlerts = 0
    $document = $word.Documents.Open($src, $false, $false)
    try {
        $document.Repaginate()
        [void]$document.Fields.Update()
        for ($i=1; $i -le $document.TablesOfContents.Count; $i++) {
            $document.TablesOfContents.Item($i).Update()
        }
        $document.Repaginate()
        for ($i=1; $i -le $document.TablesOfContents.Count; $i++) {
            $document.TablesOfContents.Item($i).UpdatePageNumbers()
        }
        $document.Save()
        $document.ExportAsFixedFormat($dst, 17)
        Write-Output "Informe exportado: $dst ($($document.ComputeStatistics(2)) paginas)"
    } finally { $document.Close(0) }
} finally { $word.Quit() }
