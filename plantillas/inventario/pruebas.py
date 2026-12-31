import csv
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from almacen import agregar, existencias
from archivos import cargar, guardar, exportar

class Inventario(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.ruta=Path(tmp.name)/"datos.json"
        self.uno=agregar([],"2026-09-01","Perfil, blanco","entrada",8)
        self.dos=agregar(self.uno,"2026-09-02","PERFIL,  blanco","salida",3)

    def test_reabrir(self):
        guardar(self.ruta,self.uno)
        guardar(self.ruta,self.dos)
        self.assertEqual(existencias(cargar(self.ruta)),[("Perfil, blanco",5)])
        self.assertEqual(len(cargar(self.ruta)),2)
        self.assertEqual(existencias(self.uno),[("Perfil, blanco",8)])

    def test_movimientos(self):
        for n in (6,0,-1,True,1.5):
            with self.assertRaises(ValueError):
                agregar(self.dos,"2026-09-03","Perfil, blanco","salida",n)
        agotado=agregar(self.dos,"2026-09-02","Perfil, blanco","salida",5)
        self.assertEqual(existencias(agotado),[("Perfil, blanco",0)])

    def test_datos_invalidos(self):
        for fecha,nombre in (("2026-08-30","Perfil"),("2026-02-30","A"),("2026-09-02","=1+1")):
            with self.assertRaises(ValueError):
                agregar(self.dos,fecha,nombre,"entrada",3)

    def test_preservar(self):
        self.ruta.write_bytes(b"otro archivo")
        with self.assertRaises(ValueError):
            guardar(self.ruta,self.uno)
        self.assertEqual(self.ruta.read_bytes(),b"otro archivo")

    def test_actualizacion_antigua(self):
        guardar(self.ruta,self.uno)
        guardar(self.ruta,self.dos)
        with self.assertRaises(ValueError):
            guardar(self.ruta,self.dos)
        self.assertEqual(cargar(self.ruta),self.dos)

    def test_csv(self):
        ruta=self.ruta.with_suffix(".csv")
        exportar(ruta,agregar(self.dos,"2026-09-03","Ángulo metálico","entrada",7))
        with ruta.open(encoding="utf-8-sig",newline="") as f:
            self.assertEqual(list(csv.reader(f)),[["Artículo","Existencias"],["Perfil, blanco","5"],["Ángulo metálico","7"]])
        with self.assertRaises(FileExistsError):
            exportar(ruta,self.uno)

if __name__=="__main__":
    unittest.main()

