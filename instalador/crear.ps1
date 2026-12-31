$ErrorActionPreference = 'Stop'
$base = Split-Path -Parent $PSScriptRoot
$tempBase = [IO.Path]::GetFullPath([IO.Path]::GetTempPath()).TrimEnd('\')
$espacio = Join-Path $tempBase ('LumbreBuild-' + [Guid]::NewGuid().ToString('N'))
[void][IO.Directory]::CreateDirectory($espacio)
$framework = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319'
$csc = Join-Path $framework 'csc.exe'
$wpf = '/lib:' + (Join-Path $framework 'WPF')
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
Push-Location -LiteralPath $base
try {
    if (!(Test-Path -LiteralPath $csc)) {throw 'Falta el compilador de .NET Framework para Windows x64.'}
    $lista = @(
        'acciones.py','dialogo.py','indicador.py','laboratorio.py','local.py','lotes.py','lumbre.py','lumbre.toml','manos.py',
        'modulos.py','motor.py','pantalla.py','perfiles.py','proyectos.py','secuencias.py','tareas.py','Lumbre.xaml','Puntero.xaml',
        'voz\reconocer.py','voz\preparar.py','Preparar voz.bat','LEEME.md','GUIA-RAPIDA.md',
        'componentes\LICENCIA-Freefall.txt','componentes\Laboratorio.md','componentes\motor.zip','componentes\python.zip',
        'componentes\laboratorio.zip','componentes\wasmtime.zip','dependencias\javalang-0.13.0-py3-none-any.whl',
        'dependencias\six-1.17.0-py2.py3-none-any.whl','plantillas\gastos\principal.py','plantillas\gastos\registro.py',
        'plantillas\gastos\pruebas.py','plantillas\inventario\almacen.py','plantillas\inventario\archivos.py',
        'plantillas\inventario\principal.py','plantillas\inventario\pruebas.py','plantillas\ventanas\pruebas.py',
        'plantillas\ventanas\principal.py','plantillas\ventanas\cotizacion.py'
    )
    $fuentes = 'Actividad.cs','Lectura.cs','Lumbre.cs','Ojos.cs','Permisos.cs','Preprompts.cs','Proyectos.cs','Puntero.cs','Voz.cs','VersionLumbre.cs','compilar.ps1'
    foreach ($archivo in ($lista + $fuentes)) {
        $ruta = Join-Path $base $archivo
        if ((Get-Item -LiteralPath $ruta).Attributes -band [IO.FileAttributes]::ReparsePoint) {throw "Archivo enlazado: $archivo"}
        $destino = Join-Path $espacio $archivo
        [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($destino))
        [IO.File]::Copy($ruta,$destino)
    }
    & (Join-Path $espacio 'compilar.ps1')
    $lista += 'LumbreActual.exe','Puntero.exe','Ojos.exe','Lectura.exe'
    $paquete = Join-Path $espacio 'Lumbre.zip'
    $zip = [IO.Compression.ZipFile]::Open($paquete,[IO.Compression.ZipArchiveMode]::Create)
    try {
        foreach ($archivo in $lista) {
            $nivel = if ($archivo.EndsWith('.zip')) {[IO.Compression.CompressionLevel]::NoCompression} else {[IO.Compression.CompressionLevel]::Optimal}
            $entrada = $zip.CreateEntry($archivo.Replace('\','/'),$nivel)
            $entrada.LastWriteTime = [DateTimeOffset]::new(2020,1,1,0,0,0,[TimeSpan]::Zero)
            $lectura = [IO.File]::OpenRead((Join-Path $espacio $archivo))
            try {
                $escritura = $entrada.Open()
                try { $lectura.CopyTo($escritura) } finally { $escritura.Dispose() }
            } finally { $lectura.Dispose() }
        }
    } finally { $zip.Dispose() }
    $sha = [Security.Cryptography.SHA256]::Create()
    $f = [IO.File]::OpenRead($paquete)
    try {$hash = [BitConverter]::ToString($sha.ComputeHash($f)).Replace('-','')} finally {$sha.Dispose();$f.Dispose()}
    $datos = Join-Path $espacio 'Datos.cs'
    [IO.File]::WriteAllText($datos,('internal class Datos {public const string SHA="'+$hash+'";}'))
    $salida = Join-Path $espacio 'Instalar Lumbre.exe'
    $version = [Reflection.AssemblyName]::GetAssemblyName((Join-Path $espacio 'LumbreActual.exe')).Version.ToString(4)
    $manifiesto = Join-Path $espacio 'Windows.manifest'
    $xml = [xml][IO.File]::ReadAllText((Join-Path $PSScriptRoot 'Windows.manifest'))
    $xml.assembly.assemblyIdentity.version = $version
    $xml.Save($manifiesto)
    & $csc /nologo /target:winexe /platform:x64 "/win32manifest:$manifiesto" /optimize+ /debug- /codepage:65001 "/out:$salida" $wpf /r:PresentationCore.dll /r:PresentationFramework.dll /r:WindowsBase.dll /r:System.Xaml.dll /r:System.Web.Extensions.dll /r:System.IO.Compression.dll /r:Microsoft.CSharp.dll "/resource:$paquete,Lumbre.zip" /resource:instalador\Vista.xaml,Vista.xaml instalador\Instalador.cs instalador\Equipo.cs instalador\Paquete.cs VersionLumbre.cs $datos
    if ($LASTEXITCODE) {throw 'No se pudo compilar el instalador.'}
    [IO.File]::Copy($salida,(Join-Path $base 'Instalar Lumbre.exe'),$true)
    'Instalador generado.'
} finally {
    Pop-Location
    $real = (Resolve-Path -LiteralPath $espacio).ProviderPath
    if ([IO.Path]::GetDirectoryName($real) -eq $tempBase -and [IO.Path]::GetFileName($real) -match '^LumbreBuild-[0-9a-f]{32}$' -and !((Get-Item -LiteralPath $real).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        Remove-Item -LiteralPath $real -Recurse -Force
    }
}
