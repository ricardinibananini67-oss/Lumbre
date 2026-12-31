param([switch]$Comprobar)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
if (![Environment]::Is64BitOperatingSystem) { throw 'Esta edición necesita Windows de 64 bits.' }
$base = $PSScriptRoot
Push-Location -LiteralPath $base
try {
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    function Obtener-Suma([string]$Archivo) {
        $sha = [Security.Cryptography.SHA256]::Create()
        try {
            $entrada = [IO.File]::OpenRead($Archivo)
            try { return [BitConverter]::ToString($sha.ComputeHash($entrada)).Replace('-', '') }
            finally { $entrada.Dispose() }
        } finally { $sha.Dispose() }
    }
    function Expandir-Componentes([string]$Destino, [string[]]$Paquetes, [string[]]$Esperados) {
        $carpeta = Join-Path $base $Destino
        $marca = Join-Path $carpeta '.instalado'
        $version = ($Paquetes | ForEach-Object { $sumas[$_] }) -join '-'
        if (Test-Path -LiteralPath $carpeta) {
            if ((Get-Item -LiteralPath $carpeta -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Ruta no válida en $Destino." }
            if (!(Test-Path -LiteralPath $marca) -or (Get-Content -LiteralPath $marca -Raw).Trim() -ne $version) {
                throw "Hay otra versión en $Destino. Cierra Lumbre y cambia de nombre esa subcarpeta para regenerarla."
            }
            foreach ($ruta in $Esperados) {
                if (!(Test-Path -LiteralPath (Join-Path $carpeta $ruta) -PathType Leaf)) { throw "Faltan componentes. Renombra $Destino para regenerarla." }
            }
            return
        }
        Write-Host "Preparando $Destino..."
        $temporal = Join-Path $base ('.preparacion-' + [Guid]::NewGuid().ToString('N'))
        $null = New-Item -ItemType Directory -Path $temporal
        try {
            foreach ($paquete in $Paquetes) {
                $archivo = Join-Path $base $paquete
                if ((Obtener-Suma $archivo) -ne $sumas[$paquete]) { throw "El paquete $paquete no coincide. Consigue una copia limpia." }
                [IO.Compression.ZipFile]::ExtractToDirectory($archivo, $temporal)
            }
            Set-Content -LiteralPath (Join-Path $temporal '.instalado') -Value $version -Encoding ASCII
            [IO.Directory]::Move($temporal, $carpeta)
        } finally {
            if ((Test-Path -LiteralPath $temporal) -and ([IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($temporal)) -eq $base) -and ([IO.Path]::GetFileName($temporal) -match '^\.preparacion-[a-f0-9]{32}$')) {
                Remove-Item -LiteralPath $temporal -Recurse -Force
            }
        }
    }
    $sumas = @{
        'componentes\laboratorio.zip' = '6a3d11436f3015e33f97f0897cd39355079c7531c6fc505cc5b408e38d88934b'
        'componentes\motor.zip' = 'e311dd6a75d4e23f8c7f91d6a5b9fe0a71077a708470ca38e3c78807ddc555cc'
        'componentes\python.zip' = '371a2dc0e57cc47c5637e13c7e01dbbcc996c060ceed1ae7c983b5c246fc3859'
        'componentes\wasmtime.zip' = '1ebb4d51ba87657406f8624c26d02e8e0ed1837184e9c405773c8dfbc4bc9e9f'
        'dependencias\javalang-0.13.0-py3-none-any.whl' = 'b203c258919b085b44b43b89effcba7291bb2d90c02906b915b39e86aa9fd8e6'
        'dependencias\six-1.17.0-py2.py3-none-any.whl' = '4721f391ed90541fddacab5acf947aa0d3dc7d27b2e1e8eda2be8970586c3274'
    }
    foreach ($archivo in $sumas.Keys) {
        if ($Comprobar -or $archivo.EndsWith('.whl')) {
            if ((Obtener-Suma (Join-Path $base $archivo)) -ne $sumas[$archivo]) { throw "Se modificó $archivo." }
        }
    }
    Expandir-Componentes 'motor-local' @('componentes\python.zip','componentes\motor.zip') @('python.exe','Lib\site-packages\freefall\__init__.py')
    Expandir-Componentes 'dependencias\lab' @('componentes\laboratorio.zip','componentes\wasmtime.zip') @('python.wasm','wasmtime\__init__.py')
    $app = Join-Path $base 'LumbreActual.exe'
    $nueva = (Get-ChildItem -LiteralPath $base -File | Where-Object { $_.Extension -in @('.cs','.xaml') } | Sort-Object LastWriteTimeUtc -Descending | Select-Object -First 1).LastWriteTimeUtc
    $compilar = $false
    foreach ($archivo in 'LumbreActual.exe','Puntero.exe','Ojos.exe','Lectura.exe') {
        if (!(Test-Path -LiteralPath $archivo) -or (Get-Item -LiteralPath $archivo).LastWriteTimeUtc -lt $nueva) { $compilar = $true }
    }
    if ($compilar) { & (Join-Path $base 'compilar.ps1') }
    if ($Comprobar) {
        $prueba = Start-Process -FilePath $app -WindowStyle Hidden -ArgumentList '--check' -PassThru -Wait
        if ($prueba.ExitCode) { throw 'No se pudo cargar la ventana.' }
        & '.\motor-local\python.exe' -B -X utf8 lumbre.py --check
        if ($LASTEXITCODE) { throw 'Falló la comprobación de Lumbre.' }
        Write-Host 'Interfaz y controlador comprobados. Los indicadores de modelo y voz son independientes.'
    } else {
        Start-Process -FilePath $app -WorkingDirectory $base -WindowStyle Normal
    }
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
} finally {
    Pop-Location
}
