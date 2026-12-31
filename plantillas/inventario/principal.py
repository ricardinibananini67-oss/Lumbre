from pathlib import Path
from datetime import datetime
import csv
from archivos import cargar, guardar, exportar
from almacen import agregar, existencias

def main():
    ruta=Path(__file__).with_name("movimientos.json")
    while True:
        opcion=input("1 Entrada   2 Salida   3 Existencias   4 Historial   5 Exportar CSV   0 Salir\n> ").strip()
        if opcion=="0":
            return
        try:
            datos=cargar(ruta)
            if opcion in ("1","2"):
                orden="entrada" if opcion=="1" else "salida"
                nuevos=agregar(datos,input("Fecha AAAA-MM-DD · "),input("Artículo · "),orden,int(input("Unidades · ")))
                guardar(ruta,nuevos)
                print("Movimiento registrado.")
            elif opcion=="3":
                for nombre, saldo in existencias(datos):
                    print(f"{nombre} · {saldo}")
            elif opcion=="4":
                for m in datos:
                    print(m["fecha"],m["articulo"],m["operacion"],m["cantidad"])
            elif opcion=="5":
                archivo=ruta.with_name(datetime.now().strftime("existencias-%Y%m%d-%H%M%S-%f.csv"))
                exportar(archivo,datos)
                print("Guardado en",archivo)
            else:
                print("Elige una opción del menú.")
        except (OSError,ValueError,csv.Error) as error:
            print("No pude completar la operación.",error)

if __name__=="__main__":
    main()

