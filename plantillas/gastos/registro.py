"""Registro local de gastos. Importes exactos y fechas de calendario."""
from datetime import date
from decimal import Decimal, InvalidOperation
import csv
from pathlib import Path

COLUMNAS = ("fecha", "categoria", "importe")

def gasto(fecha, categoria, importe):
    dia = date.fromisoformat(str(fecha))
    categoria = str(categoria).strip()
    if not categoria or categoria[0] in "=+-@" or len(categoria)>80 or not categoria.isprintable():
        raise ValueError("Escribe una categoría de texto de hasta 80 caracteres.")
    try:
        cantidad = Decimal(str(importe).strip().replace(",", "."))
        if not cantidad.is_finite() or cantidad<=0 or cantidad>Decimal("999999999.99") or cantidad!=cantidad.quantize(Decimal(".01")):
            raise ValueError("Usa un importe positivo con un máximo de dos decimales.")
    except InvalidOperation as error:
        raise ValueError("El importe no es válido.") from error
    return dia.isoformat(), categoria, f"{cantidad:.2f}"

def cargar(ruta):
    p=Path(ruta)
    if not p.exists():
        return []
    with p.open(encoding="utf-8-sig",newline="") as f:
        filas=csv.reader(f,strict=True)
        if tuple(next(filas,()))!=COLUMNAS:
            raise ValueError("El CSV existente tiene otras columnas.")
        datos=[]
        for fila in filas:
            if len(fila)!=3:
                raise ValueError("Fila de gastos incompleta.")
            datos.append(gasto(*fila))
        return datos

def registrar(ruta,fecha,categoria,importe):
    nuevo=gasto(fecha,categoria,importe)
    p=Path(ruta)
    if p.is_symlink():
        raise ValueError("Elige un archivo local.")
    existe=p.exists()
    if existe:
        cargar(p)
        with p.open("rb") as f:
            f.seek(-1,2)
            salto=f.read(1) not in (b"\n",b"\r")
    with p.open("a" if existe else "x",encoding="utf-8",newline="") as f:
        if existe and salto:
            f.write("\n")
        writer=csv.writer(f)
        if not existe:
            writer.writerow(COLUMNAS)
        writer.writerow(nuevo)
    return nuevo

def resumen(datos,mes):
    inicio=date.fromisoformat(mes+"-01")
    if inicio.isoformat()[:7]!=mes:
        raise ValueError("Usa el formato AAAA-MM.")
    totales={}
    for fecha,categoria,importe in datos:
        if fecha[:7]==mes:
            clave=categoria.casefold()
            totales[clave]=totales.get(clave,Decimal(0))+Decimal(importe)
    return dict(sorted(totales.items()))
