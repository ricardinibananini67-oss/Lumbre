from decimal import Decimal, InvalidOperation
from cotizacion import cotizar

UNIDAD="m"

def metros(campo):
    try:
        valor=Decimal(input(f"{campo} en {UNIDAD} · ").strip().replace(",","."))
        if not valor.is_finite() or not 0<valor<=1000000:
            raise ValueError("La medida está fuera del rango admitido.")
        return valor/{"m":1,"cm":100,"mm":1000}[UNIDAD]
    except InvalidOperation as e:
        raise ValueError("Escribe una medida válida.") from e

def main():
    print("Precio del marco exterior rectangular, sin vidrio, herrajes ni mano de obra.")
    try:
        r=cotizar(metros("Ancho"),metros("Alto"),input("Cantidad · "),
                  input("Precio por metro · "),input("IVA en porcentaje · "))
    except ValueError as error:
        print(error)
        return
    print(f"Perfil {r['metros']:.3f} m")
    print(f"Subtotal {r['subtotal']:.2f}\nIVA {r['iva']:.2f}\nTotal {r['total']:.2f}")

if __name__=="__main__":main()
