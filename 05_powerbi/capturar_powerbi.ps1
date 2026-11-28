param(
    [Parameter(Mandatory=$true)][ValidatePattern('^\d{3}_[a-z0-9_]+\.png$')][string]$Nombre,
    [ValidateRange(0,30)][int]$Segundos = 3
)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
Add-Type -AssemblyName System.Windows.Forms

Write-Host "Activa la ventana de Power BI y deja visible la pantalla que quieres documentar."
Start-Sleep -Seconds $Segundos

if (-not ('Andina.PowerBICaptura' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
namespace Andina {
    public static class PowerBICaptura {
        [StructLayout(LayoutKind.Sequential)]
        public struct Bounds { public int left, top, right, bottom; }
        [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
        [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
        [DllImport("dwmapi.dll")] public static extern int DwmGetWindowAttribute(IntPtr h, uint attribute, out Bounds bounds, int size);
    }
}
'@
}

$ventana = [Andina.PowerBICaptura]::GetForegroundWindow()
[uint32]$idProceso = 0
[void][Andina.PowerBICaptura]::GetWindowThreadProcessId($ventana, [ref]$idProceso)
if ((Get-Process -Id $idProceso).ProcessName -ne 'PBIDesktop') {
    throw 'La ventana activa debe pertenecer a Power BI Desktop.'
}
$marco = [Andina.PowerBICaptura+Bounds]::new()
$codigo = [Andina.PowerBICaptura]::DwmGetWindowAttribute($ventana, 9, [ref]$marco, 16)
if ($codigo -ne 0) { throw "Windows no pudo leer los bordes de la ventana. Código $codigo." }
$todas = [System.Windows.Forms.SystemInformation]::VirtualScreen
$area = [System.Drawing.Rectangle]::Intersect($todas,
    [System.Drawing.Rectangle]::FromLTRB($marco.left,$marco.top,$marco.right,$marco.bottom))
$carpeta = Join-Path $PSScriptRoot '..\08_evidencias\07_powerbi'
New-Item -ItemType Directory -Path $carpeta -Force | Out-Null
$salida = Join-Path $carpeta $Nombre
$imagen = [System.Drawing.Bitmap]::new($area.Width, $area.Height)
$grafico = [System.Drawing.Graphics]::FromImage($imagen)
try {
    $grafico.CopyFromScreen($area.Location, [System.Drawing.Point]::Empty, $area.Size, [System.Drawing.CopyPixelOperation]::SourceCopy)
    $imagen.Save($salida, [System.Drawing.Imaging.ImageFormat]::Png)
    Get-Item -LiteralPath $salida
}
finally {
    $grafico.Dispose()
    $imagen.Dispose()
}
