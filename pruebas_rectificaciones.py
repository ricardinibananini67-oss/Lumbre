"""Transcripciones sintéticas, escritorio simulado y respuestas locales deterministas."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contextlib import ExitStack
from unittest.mock import patch
import threading
import unittest
import dialogo,lumbre,perfiles,secuencias,motor
from local import Aviso
from acciones import Tarea,direccion

class Rectificaciones(unittest.TestCase):
    def setUp(self):
        s=ExitStack()
        self.addCleanup(s.close)
        self.stop=threading.Event()
        self.stop.pausa=threading.Event()
        s.enter_context(patch.object(lumbre,"stop",self.stop))
        s.enter_context(patch.object(motor,"ruta",None))
        s.enter_context(patch.object(perfiles,"actual",perfiles.Config()))
        s.enter_context(patch.object(self.stop,"wait",side_effect=lambda *_:self.stop.is_set()))
        self.send=s.enter_context(patch.object(lumbre,"send"))
        self.permiso=s.enter_context(patch.object(lumbre,"permiso",return_value=True))
        self.modelo=s.enter_context(patch.object(lumbre,"modelo",side_effect=AssertionError("turno local")))
        self.escritorio=s.enter_context(patch("manos.Manos"))
        self.ctl=self.escritorio.return_value.sesion.return_value.__enter__.return_value
        self.ctl.navegar.return_value="video"
        self.redactar=s.enter_context(patch.object(secuencias,"redactar",return_value="borrador de prueba"))
        self.hist=[]
        self.pendiente=""

    def turno(self,frase,modo="reply",nivel="ask"):
        self.send.reset_mock()
        lumbre.run(dict(mode=modo,text=frase,permission=nivel,pending=self.pendiente,history=self.hist))
        recibos=[c for c in self.send.call_args_list if c.args[0]=="result"]
        self.pendiente=""
        if self.stop.is_set():
            self.assertFalse(recibos)
            return ""
        self.assertEqual(len(recibos),1)
        c=recibos[0]
        if perfiles.origen=="control":self.pendiente=c.kwargs.get("pending","")
        self.hist.extend((dict(role="user",content=frase),dict(role="assistant",content=c.args[1])))
        return c.args[1]

    def test_rectificar_sitio_y_tema(self):
        casos=[
            ("Busca grullas en Google, perdón, mejor en YouTube","youtube","grullas"),
            ("Busca en YouTube origami, perdón, grullas, mejor en Google","google","grullas"),
            ("Busca en Google origami, perdón, en YouTube, quise decir grullas de papel","youtube","grullas de papel"),
            ("Busca en YouTube puentes, mejor en Google, corrijo, en YouTube","youtube","puentes"),
            ("Busca trenes en Google. Perdón, tranvías en YouTube. Quise decir, tranvías eléctricos","youtube","tranvias electricos"),
            ("Busca en Google el mejor teclado, perdón, mejor en YouTube","youtube","el mejor teclado")]
        for frase,sitio,tema in casos:
            with self.subTest(frase=frase):
                self.ctl.navegar.reset_mock()
                self.permiso.reset_mock()
                self.turno(frase)
                self.permiso.assert_called_once()
                self.ctl.navegar.assert_called_once_with(direccion(Tarea("sitio",sitio,tema)))

    def test_rectificar_y_cancelar(self):
        for sufijo in ("cancela","detente","olvídalo","mejor no","no lo hagas"):
            with self.subTest(sufijo=sufijo):
                r=self.turno("Busca trenes en Google, perdón, en YouTube, "+sufijo)
                self.assertIn("cancel",r.lower())
                self.assertNotIn("Verifiqué",r)
                self.assertFalse(self.pendiente)
        self.escritorio.assert_not_called()
        self.permiso.assert_not_called()

    def test_cancelacion_entre_permiso_y_envio(self):
        def pausa(*a):
            self.stop.set()
            return True
        self.stop.wait.side_effect=pausa
        self.turno("Busca pinos en Google, perdón, en YouTube, quise decir abetos")
        self.permiso.assert_called_once()
        self.escritorio.assert_not_called()

    def test_pausa_y_reanudacion_sin_segundo_envio(self):
        self.stop.pausa.set()
        pausas=[]
        def esperar(plazo):
            if plazo==.08:
                self.ctl.navegar.assert_not_called()
                pausas.append(plazo)
                self.stop.pausa.clear()
            return False
        self.stop.wait.side_effect=esperar
        self.turno("Busca en Google aves, perdón, en YouTube, quise decir tucanes")
        self.assertEqual(len(pausas),1)
        self.ctl.navegar.assert_called_once_with(direccion(Tarea("sitio","youtube","tucanes")))

    def test_cambio_de_sitio_con_otra_accion(self):
        for cambio in ("mejor en YouTube y abre calculadora","en YouTube, abre el bloc de notas",
                       "en YouTube y escribe mi dirección","mejor en YouTube y pulsa enter"):
            with self.subTest(cambio=cambio):
                self.pendiente=""
                respuesta=self.turno("Busca en Google volcanes, perdón, "+cambio)
                self.assertNotIn("Verifiqué",respuesta)
        self.escritorio.assert_not_called()
        self.permiso.assert_not_called()

    def test_foco_perdido_sin_evidencia(self):
        self.ctl.navegar.side_effect=Aviso("La barra perdió el foco. No pulsé Enter.")
        r=self.turno("Busca encinas en Google, perdón, en YouTube, corrijo, alcornoques")
        self.assertIn("perdió el foco",r)
        self.assertNotIn("Verifiqué",r)
        self.assertEqual(self.pendiente,"")
        self.ctl.navegar.assert_called_once()

    def test_respetar_el_protocolo_y_la_cancelacion(self):
        for canal in ("chat","reply"):
            for protocolo in ("ESP-NOW","ESP NOW","MIDI por Bluetooth"):
                t="Abre Arduino IDE y crea código para dos ESP32 por "+protocolo+" sin compilar"
                pasos=dialogo.resolver(t,dict(mode=canal,pending=""),"ask")[0]
                self.assertEqual([p.ruta for p in pasos],["codigo","borrador"])
        r=self.turno("Abre Arduino IDE y crea código para 2sp32 por es now, cancela")
        self.assertIn("cancel",r.lower())
        self.escritorio.assert_not_called()
        self.redactar.assert_not_called()

    def test_incidente_sin_permisos_heredados(self):
        self.ctl.borrador.side_effect=Aviso("Acción detenida antes de escribir arduino ide en buscar.")
        self.turno("Abre Arduino IDE y programa un LED, sin compilar")
        self.assertTrue(self.pendiente)
        for modo,nivel in (("chat","ask"),("reply","full")):
            req=dict(mode=modo,pending=self.pendiente)
            self.assertIsNone(dialogo.recuperar(req,nivel))
        self.turno("Pues hazlo")
        self.permiso.assert_called_once()
        self.ctl.borrador.assert_called_once()

    def test_transcripcion_incierta_de_arduino(self):
        for texto in ("Abre Arduino MIDI y crea un código para que 2sp32 se comunique en la diente. Es now.",
                      "Abre Arduino IDE y crea código para 2sp32 por es now"):
            self.pendiente=""
            resp=self.turno(texto)
            self.assertIn("ESP-NOW",resp)
            self.assertIn("?",resp)
            self.assertFalse(self.turno("Entonces, has me.").count("?"))
        self.redactar.assert_not_called()
        self.escritorio.assert_not_called()
        self.permiso.assert_not_called()
        plan=secuencias.ordenar("Escribe un código para Arduino que lea mensajes MIDI por Bluetooth")
        self.assertEqual(plan,[Tarea("codigo","Arduino")])

    def test_explicar_detencion_sin_reinventar(self):
        for modo,pregunta in (("reply","¿Por qué te detuviste?"),("chat","¿Por qué paraste?"),("reply","¿Qué pasó?")):
            with self.subTest(modo=modo,pregunta=pregunta):
                self.ctl.borrador.side_effect=Aviso("Acción detenida antes de escribir arduino ide en buscar.")
                self.turno("Abre Arduino IDE y prepara código de parpadeo sin compilar",modo)
                self.escritorio.reset_mock()
                self.redactar.reset_mock()
                self.permiso.reset_mock()
                respuesta=self.turno(pregunta,modo)
                self.assertIn("Buscar",respuesta)
                self.assertIn("Arduino IDE",respuesta)
                self.assertNotIn("borrador de prueba",respuesta)
                self.escritorio.assert_not_called()
                self.permiso.assert_not_called()
                self.redactar.assert_not_called()

    def test_sin_arrastrar_accion_despues_de_detenerse(self):
        self.ctl.borrador.side_effect=Aviso("Acción detenida antes de escribir arduino ide en buscar.")
        self.turno("Abre Arduino IDE y programa un LED, sin compilar")
        self.turno("¿Por qué te detuviste?")
        self.turno("Entonces, has me.")
        self.turno("Necesito crearnos exactamente lo que te pedí hace dos minutos antes.")
        self.permiso.assert_called_once()
        self.redactar.assert_called_once()
        self.ctl.borrador.assert_called_once()
        self.ctl.navegar.assert_not_called()
        self.modelo.assert_not_called()

if __name__=="__main__":unittest.main()
