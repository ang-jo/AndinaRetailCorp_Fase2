param(
    [string]$Libro = (Join-Path $PSScriptRoot '..\..\01_fuentes\datos_andina_retail_corp (2).xlsx'),
    [string]$Salida = $PSScriptRoot
)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
if (-not ('AndinaCapturaExcel' -as [type])) {
    Add-Type @'
using System;
using System.Runtime.InteropServices;
public static class AndinaCapturaExcel {
    [StructLayout(LayoutKind.Sequential)]
    public struct Rect { public int Left, Top, Right, Bottom; }
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr hwnd, out Rect rect);
    [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr hwnd, IntPtr after, int x, int y, int cx, int cy, uint flags);
    [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr hwnd, IntPtr dc, uint flags);
}
'@
}

function Save-Window([IntPtr]$Handle, [string]$Path) {
    $rect = [AndinaCapturaExcel+Rect]::new()
    if (-not [AndinaCapturaExcel]::GetWindowRect($Handle, [ref]$rect)) {
        throw 'La ventana de Excel no tiene dimensiones accesibles.'
    }
    $bitmap = [System.Drawing.Bitmap]::new(($rect.Right - $rect.Left), ($rect.Bottom - $rect.Top))
    $graphic = [System.Drawing.Graphics]::FromImage($bitmap)
    try {
        $dc = $graphic.GetHdc()
        try {
            $ok = [AndinaCapturaExcel]::PrintWindow($Handle, $dc, 2)
        } finally {
            $graphic.ReleaseHdc($dc)
        }
        $colores = [System.Collections.Generic.HashSet[int]]::new()
        for ($y = 20; $y -lt $bitmap.Height; $y += 9) {
            for ($x = 25; $x -lt $bitmap.Width; $x += 11) {
                [void]$colores.Add($bitmap.GetPixel($x, $y).ToArgb())
            }
        }
        if (-not $ok -or $colores.Count -lt 12) {
            throw 'PrintWindow no devolvió contenido de Excel verificable. Capture la ventana visible con Win+Mayús+S.'
        }
        $bitmap.Save($Path, [System.Drawing.Imaging.ImageFormat]::Png)
    } finally {
        $graphic.Dispose()
        $bitmap.Dispose()
    }
}

$excel = $null
$archivo = $null
$Libro = (Resolve-Path -LiteralPath $Libro).Path
[void](New-Item -ItemType Directory -Force -Path $Salida)
try {
    $excel = New-Object -ComObject Excel.Application
    $excel.DisplayAlerts = $false
    $excel.AutomationSecurity = 3
    $archivo = $excel.Workbooks.Open($Libro, 0, $true)
    $excel.Visible = $true
    $excel.WindowState = -4143
    $handle = [IntPtr]$excel.Hwnd
    [void][AndinaCapturaExcel]::SetWindowPos($handle, [IntPtr]::Zero, 0, 0, 1520, 900, 20)

    $tomas = @(
        @{ Hoja = 'Contexto'; Celda = 'B2'; Zoom = 95; Archivo = '001_excel_contexto.png' },
        @{ Hoja = 'Ventas'; Celda = 'A1'; Zoom = 100; Archivo = '002_excel_ventas.png' },
        @{ Hoja = 'Clientes'; Celda = 'A1'; Zoom = 100; Archivo = '003_excel_clientes.png' },
        @{ Hoja = 'Finanzas_Mensual'; Celda = 'A1'; Zoom = 100; Archivo = '004_excel_finanzas_mensual.png' }
    )
    foreach ($toma in $tomas) {
        $hoja = $archivo.Worksheets.Item($toma.Hoja)
        $hoja.Activate()
        # Ajustes de presentación en la sesión de solo lectura. El libro se cierra sin guardar.
        if ($toma.Hoja -eq 'Clientes') { $hoja.Range('E:G').ColumnWidth = 24 }
        if ($toma.Hoja -eq 'Finanzas_Mensual') { $hoja.Range('B:H').ColumnWidth = 22 }
        if ($toma.Hoja -eq 'Ventas') { $hoja.Range('E:E').ColumnWidth = 25 }
        $excel.ActiveWindow.Zoom = $toma.Zoom
        $excel.Goto($hoja.Range($toma.Celda), $true)
        Start-Sleep -Milliseconds 650
        $destino = Join-Path $Salida $toma.Archivo
        Save-Window $handle $destino
        Write-Output $destino
    }
} finally {
    if ($null -ne $archivo) { $archivo.Close($false) }
    if ($null -ne $excel) { $excel.Quit() }
}
