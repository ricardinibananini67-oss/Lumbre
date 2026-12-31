"""Pruebas aisladas. Ni el teclado, el ratón, la red ni el compilador son destinos reales."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from unittest.mock import Mock,patch,call
import unittest
import threading
from types import SimpleNamespace
from urllib.parse import parse_qs,urlsplit
import lumbre, manos, secuencias as s
from local import Aviso
from acciones import Tarea,direccion

class Planes(unittest.TestCase):
    def test_proyectos(self):
        for text,lang,editor in [
            ("Abre Arduino IDE y programa un LED que parpadee, no lo compiles hasta que te lo diga","Arduino","arduino ide"),
            ("Escribe código en Java en el Bloc de notas","Java","bloc de notas"),
            ("Escribe un programa en Python que muestre la fecha","Python",None),
            ("Hazme un programa para Arduino sin cargarlo","Arduino",None)]:
            with self.subTest(text=text):
                esperado=[Tarea("codigo",lang)]
                if editor:esperado.append(Tarea("borrador",editor))
                self.assertEqual(s.ordenar(text),esperado)
        self.assertEqual(s.ordenar("Abre Arduino IDE sin compilar"),[Tarea("app","arduino ide")])

    def test_limites(self):
        self.assertEqual(s.ordenar("Escribe código en Java y ejecútalo")[0].ruta,"aclarar")
        for t in ["No abras YouTube","¿Cómo abro Arduino IDE?", "No busques en Google fotos de gatos",
                  "Abre Arduino IDE pero no lo hagas","Hazme una guía sobre Java sin buscar en Internet",
                  "Si te pido abrir Chrome, qué harías", "Escribe solo en el chat un programa en Python"]:
            with self.subTest(text=t):
                self.assertFalse(any(p.ruta in s.VISIBLES for p in s.ordenar(t)))

    def test_tutoriales(self):
        for text in [
            "Busca tutoriales de Python en Google y en YouTube",
            "Busca en Google y en YouTube tutoriales sobre Python",
            "Busca un tutorial en Google y un tutorial en YouTube sobre Python",
            "Ayúdame a crear una guía para aprender Python y, a la vez, abre tutoriales en Google y un tutorial en YouTube"]:
            with self.subTest(text=text):
                plan=s.ordenar(text)
                self.assertEqual(plan[-2:],[Tarea("sitio","google","tutorial python"),Tarea("sitio","youtube","tutorial python")])
        self.assertEqual(s.ordenar("Hazme una guía para aprender a programar en Python y abre un tutorial en YouTube")[0].ruta,"guia")

    def test_pasitos(self):
        for t in ("Abre YouTube y busca videos de perros","Abre YouTube, busca videos de perros",
                  "Busca videos sobre perros en YouTube","Busca en YouTube videos de perros"):
            with self.subTest(t=t):
                self.assertEqual(s.ordenar(t),[Tarea("sitio","youtube","perros")])
        self.assertEqual(s.ordenar("Abre Calculadora y luego abre Arduino IDE"),
                         [Tarea("app","calculadora"),Tarea("app","arduino ide")])
        self.assertEqual(s.ordenar("Abre Google y YouTube"),[Tarea("sitio","google"),Tarea("sitio","youtube")])
        self.assertEqual(len(s.ordenar("Abre Google y abre Google")),1)

    def test_mixto(self):
        for mode in ("reply","chat"):
            with self.subTest(mode=mode),patch("manos.Manos") as fake,patch.object(s,"redactar",return_value="Guía de prueba") as guia, \
                 patch.object(lumbre,"send") as send,patch.object(lumbre,"permiso",return_value=True) as validar, \
                 patch.object(lumbre.stop,"wait",return_value=False):
                text="Hazme una guía para aprender Java y abre tutoriales en Google y YouTube"
                lumbre.run(dict(mode=mode,text=text,permission="full",history=[dict(role="user",content="Abre Paint")]))
                validar.assert_called_once_with(text,"screen","full")
                guia.assert_called_once()
                ctl=fake.return_value.sesion.return_value.__enter__.return_value
                self.assertEqual(ctl.navegar.call_args_list,[call("https://www.google.com/search?q=tutorial+java"),
                    call("https://www.youtube.com/results?search_query=tutorial+java")])
                self.assertTrue(any("Guía de prueba" in x.args[1] for x in send.call_args_list))
                ctl.programa.assert_not_called()
                fake.return_value.sesion.return_value.__exit__.assert_called_once()

    def test_denegada(self):
        with patch("manos.Manos") as fake,patch.object(s,"redactar") as redactar, \
             patch.object(lumbre,"send"),patch.object(lumbre,"permiso",return_value=False):
            lumbre.run(dict(mode="reply",text="Abre Arduino IDE y escribe un programa",permission="ask"))
            redactar.assert_not_called()
            fake.assert_not_called()

    def test_detener(self):
        with patch("manos.Manos") as fake:
            ctl=fake.return_value.sesion.return_value.__enter__.return_value
            ctl.navegar.side_effect=Aviso("Foco perdido")
            msg=s.ejecutar(s.ordenar("Abre Google y YouTube"),"",Mock(),threading.Event(),Mock())
            self.assertIn("Foco perdido",msg)
            ctl.navegar.assert_called_once()
            fake.return_value.sesion.return_value.__exit__.assert_called_once()

    def test_url(self):
        url=direccion(Tarea("sitio","youtube","C++ & C#"))
        self.assertEqual(parse_qs(urlsplit(url).query),{"search_query":["C++ & C#"]})
        self.assertTrue(manos.coincide(url,url))
        self.assertFalse(manos.coincide(url,url.replace("www.youtube.com","youtube.com.example.org")))
        self.assertFalse(manos.coincide(url,url.replace("https","http")))
        self.assertFalse(manos.coincide(url,url+"&extra=si"))
        self.assertFalse(manos.coincide(url,url+"#otra"))
        with self.assertRaises(Aviso):direccion(Tarea("sitio","inexistente"))

class PantallaDePrueba(unittest.TestCase):
    def setUp(self):
        self.e=object.__new__(manos.Manos)
        self.e.stop=Mock()
        self.e.stop.is_set.return_value=False
        self.e.kill=SimpleNamespace(stopped=False)
        self.e.destino=None
        self.e.mirar=self.leer
        self.e.accion=self.actuar
        self.e.programa=lambda _:dict(hwnd=9,proc="notepad")
        self.app="chrome"
        self.mov=[]
        self.focus=False
        self.valor=""
        self.h=10
        self.cambio=False
        self.mal=False
        self.tema="https://www.google.com/search?q=flores"
    def leer(self,op,target=""):
        a=dict(proc=self.app,hwnd=self.h)
        if op=="frente":return a
        if op=="invitado":return None
        return dict(a,x=88,y=22,focus=self.focus,value=self.valor,hit=True)
    def actuar(self,c,v,args,nota,comprobar=None):
        if comprobar and not comprobar():raise Aviso("Destino cambiado")
        self.mov.append((v,args))
        if v=="click":self.focus=True
        if v=="type":
            self.valor=args["text"]+("x" if self.mal else "")
            if self.cambio:self.h+=1
        if v=="press" and args["keys"]==["return"]:self.focus=False
    def test_visita(self):
        self.e.navegar(self.tema)
        self.assertEqual([v for v,a in self.mov],["click","click","type","press"])
        self.assertEqual(self.mov[-1][1]["keys"],["return"])
        self.assertEqual(self.mov[2][1]["text"],self.tema)
    def test_error_entrada(self):
        self.mal=True
        with self.assertRaises(Aviso):self.e.navegar(self.tema)
        self.assertEqual(self.mov[-1][0],"type")
    def test_perfil_tardio(self):
        intentos=[]
        def leer(op,target=""):
            if self.h==10 and op in ("url","pestana"):return None
            if op=="invitado":
                intentos.append(1)
                if len(intentos)<3:return None
                return dict(proc="chrome",hwnd=10,x=44,y=22,hit=True)
            return self.leer(op,target)
        def accion(c,v,args,nota,comprobar=None):
            self.actuar(c,v,args,nota,comprobar)
            if c.get("x")==44:self.h=11
        self.e.mirar=leer
        self.e.accion=accion
        self.e.navegar(self.tema)
        self.assertGreaterEqual(len(intentos),3)
        self.assertEqual([v for v,a in self.mov],["click","click","type","press"])
    def test_foco(self):
        self.cambio=True
        with self.assertRaises(Aviso):self.e.navegar(self.tema)
        self.assertNotIn("press",[v for v,a in self.mov])
    def test_editor(self):
        self.app="notepad"
        self.h=9
        def editor(c,v,args,nota,comprobar=None):
            self.actuar(c,v,args,nota,comprobar)
            if args.get("keys")==["control","n"]:self.h=15
        self.e.accion=editor
        self.e.borrador("bloc de notas","a = 1\nprint(a)")
        self.assertEqual([k for k,a in self.mov],["press","click","type"])
        self.assertEqual(self.mov[0][1]["keys"],["control","n"])
        self.assertEqual(self.valor,"a = 1\nprint(a)")
    def test_editor_ocupado(self):
        self.h=9
        self.app="notepad"
        self.valor="contenido anterior"
        def editor(c,v,args,nota,comprobar=None):
            self.actuar(c,v,args,nota,comprobar)
            if args.get("keys")==["control","n"]:self.h=15
        self.e.accion=editor
        with self.assertRaises(Aviso):self.e.borrador("bloc de notas","texto")
        self.assertEqual(self.valor,"contenido anterior")
        self.assertEqual(len(self.mov),1)

if __name__=="__main__":unittest.main()
