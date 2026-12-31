"""Presupuesto del marco rectangular. Las medidas se capturan en metros."""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

def numero(valor, minimo, maximo, precision):
    try:
        n=Decimal(str(valor).strip().replace(",", "."))
        if not n.is_finite() or not minimo<=n<=maximo or n.quantize(Decimal(precision))!=n:
            raise ValueError("Revisa el rango y la precisión de los datos.")
        return n
    except InvalidOperation as error:
        raise ValueError("Usa números válidos.") from error

def cotizar(ancho,alto,unidades,precio_metro,iva):
    ancho=numero(ancho,Decimal(".001"),1000,".001")
    alto=numero(alto,Decimal(".001"),1000,".001")
    cantidad=int(numero(unidades,1,100000,"1"))
    precio=numero(precio_metro,0,10000000,".01")
    tasa=numero(iva,0,100,".01")
    metros=2*(ancho+alto)*cantidad
    dinero=lambda n:n.quantize(Decimal(".01"),rounding=ROUND_HALF_UP)
    base=dinero(metros*precio)
    impuesto=dinero(base*tasa/100)
    return {"metros":metros,"subtotal":base,"iva":impuesto,"total":base+impuesto}
