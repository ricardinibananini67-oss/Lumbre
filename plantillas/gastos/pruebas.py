from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from registro import registrar, cargar, resumen, gasto

class Registro(unittest.TestCase):
    def test_meses(self):
        with TemporaryDirectory() as d:
            f=Path(d)/"gastos.csv"
            registrar(f,"2024-02-29","Café","10.05")
            registrar(f,"2024-02-03","CAFÉ","0,10")
            registrar(f,"2024-03-01","Café","2")
            registrar(f,"2024-02-11","Papel, tinta","25")
            datos=cargar(f)
            self.assertEqual(resumen(datos,"2024-02"),{"café":Decimal("10.15"),"papel, tinta":Decimal("25")})
            self.assertEqual(resumen(datos,"2024-03"),{"café":Decimal("2")})
            self.assertEqual(resumen(datos,"2024-04"),{})
    def test_rechazar(self):
        for invalido in ("-3","0","0.001","Nan","Infinity","abc"):
            with self.assertRaises(ValueError):gasto("2024-12-03","x",invalido)
        for invalida in ("=1+1","","\t+SUM","-1","a\nb"):
            with self.assertRaises(ValueError):gasto("2024-12-03",invalida,"3")
        with self.assertRaises(ValueError):gasto("2023-02-29","x",1)
    def test_preservar(self):
        with TemporaryDirectory() as d:
            f=Path(d)/"datos.csv"
            f.write_bytes(b"otras,columnas")
            with self.assertRaises(ValueError):registrar(f,"2024-03-31","x",1)
            self.assertEqual(f.read_bytes(),b"otras,columnas")
    def test_sin_salto(self):
        with TemporaryDirectory() as d:
            f=Path(d)/"datos.csv"
            f.write_bytes(b"fecha,categoria,importe\n2024-02-01,Prueba,4")
            registrar(f,"2024-02-02","Extra",1)
            self.assertEqual(len(cargar(f)),2)

if __name__=="__main__":unittest.main()
