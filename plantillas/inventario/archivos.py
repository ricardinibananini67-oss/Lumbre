import csv
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from almacen import existencias

def cargar(ruta):
    try:
        datos=Path(ruta).read_bytes()
    except FileNotFoundError:
        return []
    historial=json.loads(datos.decode("utf-8"))
    existencias(historial)
    return historial

def guardar(ruta, historial):
    ruta=Path(ruta)
    existencias(historial)
    if not historial or cargar(ruta)!=historial[:-1]:
        raise ValueError("El historial cambió. Vuelve a consultar el inventario.")
    with NamedTemporaryFile(dir=ruta.parent, delete=False) as f:
        temporal=Path(f.name)
    try:
        temporal.write_text(json.dumps(historial,ensure_ascii=False,indent=2),encoding="utf-8")
        if cargar(temporal)!=historial:
            raise ValueError("No pude verificar la copia.")
        os.replace(temporal,ruta)
    finally:
        temporal.unlink(missing_ok=True)

def exportar(ruta,historial):
    filas=existencias(historial)
    with Path(ruta).open("x",encoding="utf-8-sig",newline="") as archivo:
        tabla=csv.writer(archivo)
        tabla.writerow(("Artículo","Existencias"))
        tabla.writerows(filas)

