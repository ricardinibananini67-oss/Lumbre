"""Aperturas simuladas sin tocar el escritorio."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import unittest
from unittest.mock import Mock,patch
import asyncio
import threading
import motor
from local import Aviso
from manos import Manos

class Aperturas(unittest.TestCase):
    def setUp(self):
        self.m=object.__new__(Manos)
        self.m.stop=Mock()
        self.m.stop.is_set.return_value=False
        self.m.kill=Mock(stopped=False)
        self.m.destino=None
        self.m.send=Mock()
        self.m.clic=Mock()
        self.result=dict(hwnd=10,proc="searchhost",x=12,y=34,hit=True)
        self.m.mirar=Mock(side_effect=self.leer)
        self.ids=[]
        self.resultado=self.result
        self.abierta=Mock(return_value=None)

    def leer(self,op,target=""):
        if op=="procesos":return {"ids":self.ids[:]} if self.ids is not None else None
        if op=="resultado":return self.resultado
        raise AssertionError(op)

    def abrir(self):
        with patch("manos.motor.espera_app",return_value=6):
            return self.m.abrir_resultado("calculadora","Calculadora",{"calculatorapp"},self.result,self.abierta)

    def test_apertura_lenta(self):
        self.abierta.return_value={"hwnd":20,"proc":"calculatorapp"}
        self.assertEqual(self.abrir()["hwnd"],20)
        self.m.clic.assert_called_once()
        self.abierta.assert_called_once_with(12)

    def test_reintento_confirmado(self):
        self.abierta.side_effect=[None,{"hwnd":20}]
        self.assertEqual(self.abrir()["hwnd"],20)
        self.assertEqual(self.m.clic.call_count,2)
        self.assertEqual(self.abierta.call_count,2)

    def test_proceso_en_arranque(self):
        def espera(_):
            self.ids=[123]
            return None
        self.abierta.side_effect=espera
        self.assertIsNone(self.abrir())
        self.m.clic.assert_called_once()

    def test_proceso_preexistente_o_lector_fallido(self):
        for ids in ([123],None):
            with self.subTest(ids=ids):
                self.setUp()
                self.ids=ids
                self.assertIsNone(self.abrir())
                self.m.clic.assert_called_once()

    def test_resultado_cambio(self):
        self.resultado=dict(self.result,hwnd=11)
        self.assertIsNone(self.abrir())
        self.m.clic.assert_called_once()

    def test_cambio_durante_espera(self):
        def cambiar(_):self.resultado=None
        self.m.stop.wait.side_effect=cambiar
        self.assertIsNone(self.abrir())
        self.m.clic.assert_called_once()

    def test_cancelacion(self):
        def cancelar(_):self.m.stop.is_set.return_value=True
        self.m.stop.wait.side_effect=cancelar
        with self.assertRaises(Aviso):self.abrir()
        self.m.clic.assert_called_once()

    def test_sin_bucle(self):
        self.assertIsNone(self.abrir())
        self.assertEqual(self.m.clic.call_count,2)

class Esperas(unittest.IsolatedAsyncioTestCase):
    async def test_ventana_cambia(self):
        self.assertTrue(await motor.esperar_cambio_ventana(1,lambda:2,threading.Event(),.1))

    async def test_cancelada(self):
        stop=threading.Event()
        stop.set()
        frente=Mock()
        self.assertFalse(await motor.esperar_cambio_ventana(1,frente,stop,.1))
        frente.assert_not_called()

    async def test_sin_cambio(self):
        self.assertFalse(await motor.esperar_cambio_ventana(1,lambda:1,threading.Event(),.01))

if __name__=="__main__":unittest.main()
