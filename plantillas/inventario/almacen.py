"""Control de existencias sin dependencias externas."""
from datetime import date
import re

def movimiento(fecha, articulo, operacion, cantidad):
    if not isinstance(fecha, str) or date.fromisoformat(fecha).isoformat()!=fecha:
        raise ValueError("Usa una fecha válida AAAA-MM-DD.")
    if not isinstance(articulo, str) or not re.fullmatch(r"[^\W_][\w .,/()-]{0,79}", articulo.strip()):
        raise ValueError("Indica un artículo que comience por una letra o un número.")
    if operacion not in ("entrada","salida"):
        raise ValueError("Usa entrada o salida.")
    if type(cantidad) is not int or not 1 <= cantidad <= 10**9:
        raise ValueError("Usa una cantidad entera positiva de hasta mil millones.")
    return dict(fecha=fecha, articulo=" ".join(articulo.split()), operacion=operacion, cantidad=cantidad)

def existencias(historial):
    if type(historial) is not list:
        raise ValueError("Se esperaba una lista de movimientos.")
    saldos={}
    anterior=""
    for registro in historial:
        if type(registro) is not dict or set(registro)!={"fecha","articulo","operacion","cantidad"}:
            raise ValueError("Movimiento incompleto.")
        m=movimiento(**registro)
        if m["fecha"]<anterior:
            raise ValueError("Registra los movimientos en orden de fecha.")
        anterior=m["fecha"]
        clave=m["articulo"].casefold()
        nombre, saldo=saldos.get(clave,(m["articulo"],0))
        saldo+=m["cantidad"] if m["operacion"]=="entrada" else -m["cantidad"]
        if saldo<0:
            raise ValueError("Las existencias son insuficientes para esa salida.")
        saldos[clave]=(nombre,saldo)
    return [saldos[k] for k in sorted(saldos)]

def agregar(historial, fecha, articulo, operacion, cantidad):
    propuesta=historial+[movimiento(fecha, articulo, operacion, cantidad)]
    existencias(propuesta)
    return propuesta

