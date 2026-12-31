from pathlib import Path
from decimal import Decimal
import csv
from registro import registrar, cargar, resumen

def main():
    ruta=Path(__file__).with_name("gastos.csv")
    while True:
        opcion=input("1 Agregar gasto   2 Resumen mensual   0 Salir\n> ").strip()
        try:
            if opcion=="0":
                return
            if opcion=="1":
                registrar(ruta,input("Fecha AAAA-MM-DD · "),input("Categoría · "),input("Importe · "))
                print("Gasto registrado.")
            elif opcion=="2":
                totales=resumen(cargar(ruta),input("Mes AAAA-MM · ").strip())
                for nombre,total in totales.items():
                    print(f"{nombre:<25} {total:>12.2f}")
                print(f"Total del mes {sum(totales.values(),Decimal(0)):.2f}")
            else:
                print("Elige 1, 2 o 0.")
        except (ValueError,OSError,csv.Error) as error:
            print("No se pudo completar la operación.",error)

if __name__=="__main__":
    main()
