#Requires -Version 5.1
[CmdletBinding(DefaultParameterSetName='Proceso')]
param(
    [Parameter(ParameterSetName='Proceso', Mandatory)]
    [int]$IdProceso,
    [Parameter(ParameterSetName='Ventana', Mandatory)]
    [long]$IdVentana,
    [Parameter(Mandatory)]
    [string]$Destino,
    [switch]$Pantalla
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
if (-not ('AndinaEvidenceWindow' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class AndinaEvidenceWindow {
    [StructLayout(LayoutKind.Sequential)] public struct Rect { public int L,T,R,B; }
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr hwnd, out Rect rect);
    [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr hwnd, IntPtr dc, uint mode);
    [DllImport("user32.dll")] public static extern bool ShowWindowAsync(IntPtr hwnd, int mode);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hwnd);
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
}
'@
}
[void][AndinaEvidenceWindow]::SetProcessDPIAware()
$handle = if ($PSCmdlet.ParameterSetName -eq 'Proceso') {
    (Get-Process -Id $IdProceso).MainWindowHandle
} else { [IntPtr]$IdVentana }
if ($handle -eq [IntPtr]::Zero) { throw 'La aplicación debe tener una ventana abierta.' }
[void][AndinaEvidenceWindow]::ShowWindowAsync($handle, 9)
if ($Pantalla) {
    [void][AndinaEvidenceWindow]::SetForegroundWindow($handle)
    Start-Sleep -Milliseconds 500
    if ([AndinaEvidenceWindow]::GetForegroundWindow() -ne $handle) {
        throw 'Windows no pudo activar la ventana. Actívela y vuelva a ejecutar.'
    }
}
$rect = [AndinaEvidenceWindow+Rect]::new()
if (-not [AndinaEvidenceWindow]::GetWindowRect($handle, [ref]$rect)) {
    throw 'No se pudo obtener el tamaño de la ventana.'
}
$width = $rect.R - $rect.L
$height = $rect.B - $rect.T
if ($width -lt 200 -or $height -lt 150) { throw "Ventana demasiado pequeña: ${width}x${height}." }
$bitmap = [Drawing.Bitmap]::new($width, $height)
$graphics = [Drawing.Graphics]::FromImage($bitmap)
try {
    if ($Pantalla) {
        $graphics.CopyFromScreen($rect.L, $rect.T, 0, 0, $bitmap.Size)
    } else {
        $device = $graphics.GetHdc()
        try {
            if (-not [AndinaEvidenceWindow]::PrintWindow($handle, $device, 2)) {
                throw 'PrintWindow falló. Vuelva a ejecutar con -Pantalla en el escritorio interactivo.'
            }
        } finally { $graphics.ReleaseHdc($device) }
    }
    $target = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Destino)
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($target))
    $bitmap.Save($target, [Drawing.Imaging.ImageFormat]::Png)
    Write-Output "$target | ${width}x${height}"
} finally {
    $graphics.Dispose()
    $bitmap.Dispose()
}
