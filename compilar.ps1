$ErrorActionPreference = 'Stop'
$framework = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319'
$compiler = Join-Path $framework 'csc.exe'
$wpf = '/lib:' + (Join-Path $framework 'WPF')
Push-Location -LiteralPath $PSScriptRoot
try {
    & $compiler /nologo /codepage:65001 /target:exe /out:Puntero.exe $wpf /r:PresentationCore.dll /r:PresentationFramework.dll /r:WindowsBase.dll /r:System.Xaml.dll /resource:Puntero.xaml,Puntero.xaml Puntero.cs
    if ($LASTEXITCODE) {throw 'Error de compilacion del puntero.'}
    & $compiler /nologo /codepage:65001 /target:exe /out:Ojos.exe $wpf /r:WindowsBase.dll /r:UIAutomationClient.dll /r:UIAutomationTypes.dll /r:System.Web.Extensions.dll /r:System.Drawing.dll /r:System.Runtime.dll /r:System.Runtime.WindowsRuntime.dll /r:System.Runtime.InteropServices.WindowsRuntime.dll "/r:$env:windir\System32\WinMetadata\Windows.Media.winmd" "/r:$env:windir\System32\WinMetadata\Windows.Foundation.winmd" "/r:$env:windir\System32\WinMetadata\Windows.Graphics.winmd" "/r:$env:windir\System32\WinMetadata\Windows.Globalization.winmd" "/r:$env:windir\System32\WinMetadata\Windows.Storage.winmd" Ojos.cs
    if ($LASTEXITCODE) {throw 'Error de compilacion del lector de controles.'}
    & $compiler /nologo /codepage:65001 /target:exe /out:Lectura.exe $wpf /r:WindowsBase.dll /r:UIAutomationClient.dll /r:UIAutomationTypes.dll /r:System.Web.Extensions.dll Lectura.cs
    if ($LASTEXITCODE) {throw 'Error de compilacion del lector.'}
    & $compiler /nologo /codepage:65001 /target:winexe /out:LumbreActual.exe $wpf /r:PresentationCore.dll /r:PresentationFramework.dll /r:WindowsBase.dll /r:System.Xaml.dll /r:System.Web.Extensions.dll /r:System.Speech.dll VersionLumbre.cs Lumbre.cs Voz.cs Permisos.cs Preprompts.cs Proyectos.cs Actividad.cs
    if ($LASTEXITCODE) {throw 'Error de compilacion de la interfaz.'}
    $test=Start-Process -WindowStyle Hidden -FilePath (Join-Path $PSScriptRoot 'LumbreActual.exe') -ArgumentList '--check' -Wait -PassThru
    if ($test.ExitCode) {throw 'Fallo al cargar la interfaz.'}
    'Lumbre lista.'
} finally {
    Pop-Location
}
