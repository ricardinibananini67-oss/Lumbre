import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import unittest
from unittest.mock import patch,call
import lumbre
import secuencias as s
from acciones import Tarea

TEXTO=("Busque videos de miedo en YouTube. Después de esa tarea, haz abre una pestaña de Google. "
       "Busque imágenes de perros en esa pestaña y al final de todas esas acciones haz una cuenta aleatoria en la calculadora de mi computadora.")
PLAN=[Tarea("sitio","youtube","miedo"),Tarea("sitio","imagenes","perros"),Tarea("cuenta","calculadora","aleatoria")]

class OrdenCompuesta(unittest.TestCase):
    def test_captura(self):
        self.assertEqual(s.ordenar(TEXTO),PLAN)
    def test_sin_permiso(self):
        with patch.object(lumbre,"permiso",return_value=False),patch.object(lumbre,"ejecutar") as ejecutar,patch.object(lumbre,"send"):
            lumbre.run(dict(mode="reply",text=TEXTO,permission="full"))
            ejecutar.assert_not_called()
    def test_secuencia_y_confirmacion(self):
        for text,history in [(TEXTO,[]),("Pues hazlo.",[dict(role="user",content=TEXTO),
                dict(role="assistant",content="Entendido. Busco videos de miedo en YouTube.")])]:
            with self.subTest(text=text),patch.object(lumbre,"permiso",return_value=True),patch.object(lumbre,"send"), \
                    patch.object(lumbre.stop,"wait",return_value=False),patch.object(lumbre,"nota"), \
                    patch("manos.Manos") as fake:
                ctl=fake.return_value.sesion.return_value.__enter__.return_value
                ctl.cuenta_aleatoria.return_value="Suma verificada."
                lumbre.run(dict(mode="reply",text=text,permission="full",history=history))
                self.assertEqual(ctl.navegar.call_count,2)
                ctl.cuenta_aleatoria.assert_called_once()
    def test_negaciones(self):
        self.assertIsNone(s.compuesta("no busques videos en youtube y luego haz una cuenta aleatoria en la calculadora"))
        self.assertNotEqual(s.ordenar("¿Cómo puedo buscar videos de miedo en YouTube?")[0].ruta,"sitio")

if __name__=="__main__":unittest.main()
