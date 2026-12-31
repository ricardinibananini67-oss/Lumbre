"""Instalación opcional de voz independiente del entorno Python del autor."""
from pathlib import Path
import hashlib
import os
import subprocess
import sys
import tempfile
import urllib.request
import venv

DESTINO = Path(os.environ["LOCALAPPDATA"]) / "Lumbre" / "Voz-v1"
BASE = "https://huggingface.co/Systran/faster-whisper-small/resolve/536b0662742c02347bc0e980a01041f333bce120/"
MODELO = {
    "config.json": "b55496ac7940a7ae47d2c01eab40edfd8701feec1229d9cce3b40014383fb828",
    "model.bin": "3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671",
    "tokenizer.json": "fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab",
    "vocabulary.txt": "34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913",
}

def verificar(ruta, esperado):
    with ruta.open("rb") as lector:
        return hashlib.file_digest(lector, "sha256").hexdigest() == esperado

def obtener(nombre, esperado):
    carpeta = DESTINO / "modelo"
    carpeta.mkdir(exist_ok=True, parents=True)
    archivo = carpeta / nombre
    if archivo.is_file() and verificar(archivo, esperado):
        return
    print("Descargando y verificando", nombre, flush=True)
    with tempfile.TemporaryDirectory(dir=carpeta) as temporal:
        ruta = Path(temporal) / nombre
        with urllib.request.urlopen(BASE + nombre, timeout=90) as respuesta, ruta.open("wb") as salida:
            while datos := respuesta.read(1024*1024):
                salida.write(datos)
                if salida.tell() > 500_000_000:
                    raise ValueError("Tamaño de descarga inesperado.")
        if not verificar(ruta, esperado):
            raise ValueError("La descarga no coincide con el modelo previsto.")
        ruta.replace(archivo)

def preparar(gpu):
    if sys.version_info[:2] != (3, 11) or sys.maxsize < 2**32:
        raise RuntimeError("Se requiere Python 3.11 de 64 bits.")
    entorno = DESTINO / "motor"
    python = entorno / "Scripts" / "python.exe"
    venv.EnvBuilder(with_pip=True).create(entorno)
    paquetes = ["faster-whisper==1.2.1", "sounddevice>=0.5,<0.6", "numpy>=1.26,<3"]
    if gpu:
        paquetes.extend(["nvidia-cublas-cu12>=12.4,<13","nvidia-cudnn-cu12>=9,<10","nvidia-cuda-nvrtc-cu12>=12,<13"])
    subprocess.run([str(python), "-I", "-m", "pip", "--isolated", "--disable-pip-version-check",
                    "install", "--index-url", "https://pypi.org/simple", "--only-binary=:all:", *paquetes], check=True)
    for nombre, esperado in MODELO.items():
        obtener(nombre, esperado)
    opcion = DESTINO / "usar-cuda"
    anterior = opcion.exists()
    if gpu:
        opcion.touch()
    else:
        opcion.unlink(missing_ok=True)
    try:
        subprocess.run([str(python), "-I", "-B", "-X", "utf8", str(Path(__file__).with_name("reconocer.py")), "--check"], check=True)
    except BaseException:
        if anterior:
            opcion.touch()
        else:
            opcion.unlink(missing_ok=True)
        raise
    print("Voz preparada. Abre Lumbre de nuevo.")

if __name__ == "__main__":
    print("Cierra Lumbre antes de continuar. Se instalarán bibliotecas de PyPI y Whisper Small de Hugging Face en tu perfil de Windows.")
    print("1. CPU (descarga más pequeña)    2. NVIDIA CUDA 12 (varios GB)    0. Salir")
    eleccion = input("Elige una opción y pulsa Enter. ").strip()
    if eleccion in ("1","2"):
        try:
            preparar(eleccion=="2")
        except Exception as error:
            print("No se pudo preparar la voz.", type(error).__name__)
            print("Comprueba la conexión y el espacio libre. Si falla NVIDIA, prueba la opción CPU.")
            sys.exit(1)
