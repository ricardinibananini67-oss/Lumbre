"""Comprueba las rutas de control sin inyectar teclas en el escritorio."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit
import threading
from contextlib import contextmanager
from unittest.mock import Mock
from secuencias import ordenar
from acciones import clasificar, confirmar
import lumbre


@contextmanager
def navegador(side_effect=None):
    # Doble aislado del escritorio. No se crean capturas ni se envían teclas.
    with patch("manos.Manos") as manos:
        stub=manos.return_value.sesion.return_value.__enter__.return_value
        stub.navegar.side_effect=side_effect
        yield stub.navegar

class Aislada(unittest.TestCase):
    def setUp(self):
        p=patch.object(lumbre.stop,"wait",return_value=False)
        p.start()
        self.addCleanup(p.stop)
        bloqueo=patch("manos.make_input_backend",side_effect=AssertionError("entrada real en una prueba"))
        bloqueo.start()
        self.addCleanup(bloqueo.stop)

class Permisos(Aislada):
    def test_pregunta_captura(self):
        frase="Puedes abrir YouTube, coma, editar archivos o qué puedes hacer localmente en mi computador."
        self.assertEqual(clasificar(frase).ruta,"info")
        self.assertEqual(clasificar("¿Puedes usar el ratón y el teclado?").ruta,"info")

    def test_conversar(self):
        for s in ["No abras YouTube","Dime cómo pulsar la tecla Enter","¿Cómo puedo abrir el navegador?",
                  "¿Qué significa hacer clic?", "Escribe un poema sobre una ventana", "Escribe un ejemplo de código para controlar el ratón",
                  "Si te pido que abras YouTube, ¿funciona?", "Abre Chrome pero no lo hagas", "Hola", "Hoy tuve una llamada"]:
            with self.subTest(s=s):self.assertEqual(clasificar(s).ruta,"chat")

    def test_ordenes(self):
        for s,r in [("Abre YouTube","sitio"),("Abre el bloc de notas","app"),
                    ("Lumbre, abre la calculadora, por favor","app"),("Abre YouTube y busca música","screen"),
                    ("¿Puedes hacer clic en el botón Aceptar?","screen"),("Mueve el mouse al centro de la pantalla","screen"),
                    ("Usa el ratón para hacer doble clic en la carpeta de pruebas","screen"),
                    ("Presiona la tecla F5","screen"),("Escribe hola en el editor","screen"),
                    ("¿Qué ves en mi pantalla?","lectura"),("Descarga las tres partes visibles","files")]:
            with self.subTest(s=s):self.assertEqual(clasificar(s).ruta,r)

    def test_matriz(self):
        for order,expected in [
            ("Abre YouTube",[True,False,False]),
            ("Haz clic en el botón verde",[True,False,False]),
            ("Guarda el archivo",[True,True,False]),
            ("Escribe hola en el editor",[True,True,False]),
            ("Descarga los archivos visibles",[True,True,False]),
            ("Borra el archivo",[True,True,True]),
            ("Pulsa el botón de pago",[True,True,True])]:
            with self.subTest(s=order):
                route=clasificar(order).ruta
                self.assertEqual([confirmar(n,route,order) for n in ("ask","auto","full")],expected)
                self.assertTrue(confirmar("desconocido",route,order))

    def test_sin_autorizacion(self):
        for mode in ("chat","reply","screen","files"):
            with self.subTest(mode=mode),patch.object(lumbre,"permiso",return_value=False), \
                patch.object(lumbre,"ejecutar") as abrir,patch.object(lumbre,"modelo") as modelo, \
                patch.object(lumbre,"send") as send:
                lumbre.run(dict(text="Abre YouTube",mode=mode,live=True,permission="ask"))
                abrir.assert_not_called();modelo.assert_not_called()
                self.assertIn("cancelada",send.call_args.args[1])

    def test_permisos_vinculados(self):
        for ok in [False,True]:
            def responder(kind,text,**kw):
                lumbre.answers.put({"token":kw["token"] if ok else "otro","ok":True})
            with patch.object(lumbre,"send",side_effect=responder):
                self.assertIs(lumbre.permiso("Abre Paint","app","ask"),ok)

    def test_abrir_sitio_solo_con_destino_explicito(self):
        for mode in ("chat","reply"):
            with patch.object(lumbre,"send"),patch.object(lumbre,"permiso",return_value=True), \
                    navegador() as abrir, patch.object(lumbre,"modelo") as modelo:
                lumbre.run(dict(text="Abre YouTube",mode=mode,permission="full"))
                abrir.assert_called_once_with("https://www.youtube.com/")
                modelo.assert_not_called()

    def test_sin_mandos_desde_historial(self):
        with patch.object(lumbre,"permiso") as permiso,patch.object(lumbre,"modelo"), \
             patch.object(lumbre,"conversar",return_value="Abre YouTube"),patch.object(lumbre,"send"), \
             navegador() as abrir:
            lumbre.run(dict(mode="reply",text="Buenos días",permission="full",
                history=[{"role":"user","content":"Abre YouTube"}]))
            permiso.assert_not_called();abrir.assert_not_called()

    def test_simulacion(self):
        with patch.object(lumbre,"permiso") as permiso,patch.object(lumbre,"modelo"), \
             patch("pantalla.pantalla",return_value="ok") as run,patch.object(lumbre,"send"):
            lumbre.run(dict(mode="screen",live=False,permission="full",text="Haz clic en aceptar"))
            self.assertIs(run.call_args.args[1],False);permiso.assert_not_called()

    def test_llamada_y_chat_hacia_motor(self):
        for mode in ("chat","reply"):
            with patch.object(lumbre,"permiso",return_value=True),patch.object(lumbre,"modelo"), \
                    patch("pantalla.pantalla",return_value="ok") as run,patch.object(lumbre,"send"):
                lumbre.run(dict(mode=mode,live=False,permission="auto",text="Haz clic en aceptar"))
                self.assertIs(run.call_args.args[1],True)
                lumbre.run(dict(mode=mode,live=False,permission="auto",text="¿Qué ves en mi pantalla?"))
                self.assertIs(run.call_args.args[1],False)

class Busquedas(Aislada):
    def test_busquedas_por_voz_y_teclado(self):
        casos=[
            ("Busca a la ardilla de Arthur Morgan, la ardilla con sombrero que salen de arte de hecho. "
             "Buscala en Google. Quiero una foto de esa ardilla.", "ardilla de Arthur Morgan, la ardilla con sombrero que salen de arte de hecho", True),
            ("¿Puedes buscar en Google imágenes de un tucán?", "un tucán", True),
            ("Oye, Lumbre, búscame una foto del volcán en Google, por favor.", "volcán", True),
            ("Busca fotos de una ventana corrediza", "una ventana corrediza", True),
            ("Busca en Google C++ & C#","C++ & C#", False),
            ("Abre Google y busca café molido","café molido",False),
            ("Búsqueme en Google Imágenes un ratón", "un ratón", True),
            ("Busca Google Chrome en Google", "Google Chrome", False),
            ("Busca un colibrí, búscalo en Google, quiero una foto", "un colibrí", True),
        ]
        for mode in ("reply","chat"):
            for text,topic,image in casos:
                with self.subTest(mode=mode,text=text),navegador() as abrir, \
                     patch.object(lumbre,"permiso",return_value=True) as permiso, \
                     patch.object(lumbre,"send") as send,patch.object(lumbre,"modelo") as modelo, \
                     patch("pantalla.pantalla") as pantalla:
                    lumbre.run(dict(mode=mode,text=text,permission="full",
                        history=[{"role":"user","content":"Nota personal del turno anterior"}]))
                    permiso.assert_called_once_with(text,"screen","full")
                    abrir.assert_called_once()
                    link=urlsplit(abrir.call_args.args[0])
                    self.assertEqual((link.scheme,link.netloc,link.path,link.fragment),("https","www.google.com","/search",""))
                    self.assertEqual(parse_qs(link.query),{"q":[topic],**({"udm":["2"]} if image else {})})
                    modelo.assert_not_called();pantalla.assert_not_called()
                    self.assertIn("Verifiqué la dirección",send.call_args.args[1])

    def test_aclarar_sin_actuar(self):
        for text in [
            "La ardilla de Arthur Morgan, la ardilla con sombrero que sale desde el red redemption 2. Búsquela en publicar una foto de la ardilla.",
            "Busca una foto de un gato y publícala",
            "Búscala en Google", "Busca fotos de esa ardilla", "Busca en Google mi contraseña",
            "Busca una foto de la luna. Mi teléfono es privado.",
        ]:
            with self.subTest(text=text),patch.object(lumbre,"permiso") as permiso, \
                 navegador() as abrir,patch.object(lumbre,"modelo") as modelo, \
                 patch.object(lumbre,"send") as send:
                self.assertEqual(clasificar(text).ruta,"aclarar")
                lumbre.run(dict(mode="reply",text=text,permission="full"))
                abrir.assert_not_called();permiso.assert_not_called();modelo.assert_not_called()
                self.assertEqual(send.call_args.args[0],"result")
                self.assertNotIn("No puedo",send.call_args.args[1])

    def test_peticion_y_alcance(self):
        for text in ["No busques en Google fotos de perros", "¿Cómo se busca en Google una imagen?",
                     "Busca en Google un dibujo pero no lo hagas", "Dime cómo buscar una foto en Google",
                     "Busca en mi carpeta una foto", "Busca el archivo en Google Drive",
                     "Busca en esta página la palabra imagen", "Busca en Google Maps Toluca"]:
            with self.subTest(text=text):self.assertNotEqual(clasificar(text).ruta,"sitio")
        self.assertEqual(clasificar("Busca una foto en Google y guárdala en Descargas").ruta,"screen")
        self.assertEqual(clasificar("Usa el ratón para buscar en Google una foto de un cometa").ruta,"screen")
        text="Busca en Google una foto de un cometa"
        for nivel,confirm in [("ask",True),("auto",True),("full",False)]:
            def negar(kind,text,**kw):
                if kind=="action":
                    self.assertEqual(kw["confirm"],confirm)
                    self.assertEqual(kw["route"],"screen")
                    lumbre.answers.put(dict(token=kw["token"],ok=False))
            with self.subTest(nivel=nivel),patch.object(lumbre,"send",side_effect=negar) as send, \
                 navegador() as abrir:
                lumbre.run(dict(mode="chat",text=text,permission=nivel))
                abrir.assert_not_called()
                self.assertIn("cancelada",send.call_args.args[1])

    def test_error_del_navegador(self):
        with navegador(OSError),patch.object(lumbre,"send") as send, \
             patch.object(lumbre,"permiso",return_value=True),patch("pantalla.pantalla") as pantalla:
            lumbre.run(dict(mode="reply",text="Busca en Google el clima de Toluca",permission="full"))
            self.assertIn("Windows",send.call_args.args[1])
            pantalla.assert_not_called()

    def test_informe_de_foco(self):
        from pantalla import Control,informe,Aviso
        c=Control()
        c.resultado=SimpleNamespace(status="stopped",summary="press failed: target app is not in front; nothing was typed")
        with self.assertRaisesRegex(Aviso,"ventana de destino"):informe(c,True,"pulsa Enter")
        c.resultado.summary="duplicate"
        with self.assertRaisesRegex(Aviso,"repetida"):informe(c,True,"pulsa Enter")

if __name__=="__main__":
    unittest.main()
