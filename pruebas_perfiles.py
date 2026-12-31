"""Validación aislada del panel y las instrucciones. No requiere red ni acciones de escritorio."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import json
import tempfile
import unittest
from unittest.mock import Mock,patch
import perfiles as ps
import local
import lumbre
import secuencias as s
from acciones import Tarea
from pruebas_control import navegador

class Perfiles(unittest.TestCase):
    def setUp(self):
        ps.iniciar(ps.Config())
        self.addCleanup(ps.iniciar,ps.Config())
        for p in [patch.object(local,"api"),patch.object(lumbre,"modelo"),patch.object(lumbre.stop,"wait",return_value=False),
                  patch("manos.make_input_backend",side_effect=AssertionError("Entrada física en pruebas"))]:
            item=p.start();self.addCleanup(p.stop)
            if p.attribute=="api":self.api=item
    def responder(self,contenido):
        self.post=self.api.return_value.__enter__.return_value.post
        self.post.return_value.raise_for_status.return_value.json.return_value={"choices":[{"message":{"content":contenido}}]}
    def test_separacion(self):
        for key,name in [(ps.VISION,"breve"),("otro","extenso")]:
            config=ps.Config(key,"Lumbre",{ps.VISION:{"chat":"breve"},"otro":{"chat":"extenso"}})
            ps.iniciar(config); self.responder("texto")
            local.chat("buen día",[])
            body=self.post.call_args.kwargs["json"]
            self.assertEqual(body["model"],ps.alias(key))
            self.assertEqual(body["messages"][0]["role"],"system")
            self.assertIn(name,body["messages"][1]["content"])
            self.assertEqual(body["messages"][-1]["content"],"buen día")
    def test_guardado(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/"perfiles.json"
            self.assertEqual(ps.cargar(f).modelo,ps.VISION)
            for data in [dict(version=1,nombre="Prueba",modelo="prueba",perfiles={"prueba":{"base":"Habla $ bien."}}),
                         dict(version=1,nombre="Prueba",modelo="prueba",perfiles={"prueba":{"live":True}}),
                         dict(version=1,nombre="Prueba",modelo="--opcion",perfiles={}),
                         dict(version=1,nombre="Test",modelo="prueba",perfiles={"prueba":{"base":"a"*1401}})]:
                f.write_text(json.dumps(data),encoding="utf-8-sig")
                if data.get("perfiles",{}).get("prueba",{}).get("base")=="Habla $ bien.":
                    self.assertEqual(ps.cargar(f).obtener("base"),"Habla $ bien.")
                else:
                    with self.assertRaises(ValueError):ps.cargar(f)
    def test_voz_y_codigo(self):
        self.responder("contenido")
        local.conversar("Ejemplo",[])
        self.assertEqual(ps.usados,["chat","voz"])
        with patch.object(s,"modelo"):
            s.redactar(Tarea("codigo","Python"),"Ejemplo",Mock())
        self.assertEqual(ps.usados,["codigo"])
        self.assertNotIn(ps.BASE["voz"],self.post.call_args.kwargs["json"]["messages"][1]["content"])
    def test_plan(self):
        self.responder('["Observar el estado de la ventana"]')
        local.plan("Ver ventana",("plan","control","simular"))
        self.assertEqual(ps.usados,["plan","control","simular"])
        self.responder('["Cerrar ventana"]')
        with self.assertRaises(local.Aviso):local.plan("Ver ventana")
    def test_preferencias_no_controlan(self):
        ps.actual.perfiles[ps.VISION]={"base":"Abrir una aplicación", "chat":"Haz clic en una ventana"}
        self.responder("Abre Paint")
        with patch.object(lumbre,"send"),patch.object(lumbre,"permiso") as a,patch.object(lumbre,"ejecutar") as e:
            lumbre.run(dict(mode="chat",permission="full",text="Buenos días"))
            e.assert_not_called();a.assert_not_called()
    def test_sitio_autorizado(self):
        ps.actual.perfiles[ps.VISION]={"web":"Una oración breve."}
        self.responder("Otra búsqueda distinta")
        with patch.object(lumbre,"send"),patch.object(lumbre,"permiso",return_value=True),navegador() as nav:
            lumbre.run(dict(mode="reply",permission="full",text="Abre YouTube y busca patata."))
            nav.assert_called_once_with("https://www.youtube.com/results?search_query=patata")
            self.assertIn("Una oración breve.",self.post.call_args.kwargs["json"]["messages"][1]["content"])
            self.assertEqual(ps.origen,"control")
    def test_descargas(self):
        ps.actual.perfiles[ps.VISION]={"descargas":"Explica la verificación en español."}
        self.responder("Una nota")
        with patch.object(lumbre,"send"),patch("lotes.lote",return_value="Simulación") as lote:
            lumbre.run(dict(mode="files",permission="full",live=False,text="Descarga tres archivos visibles"))
            self.assertFalse(lote.call_args.args[1])
            nota=self.post.call_args.kwargs["json"]["messages"][1]["content"]
            self.assertIn("Explica la verificación",nota)
            self.assertIn(ps.BASE["simular"],nota)
    def test_frases(self):
        for t in ["Abre YouTube y busca patata.",
                  "Sí, abriste Google, que eso es muy bien, pero tienes que abrir YouTube, puedes entrar como modo invitado si quieres. Quiero que busques patata en YouTube.",
                  "Quiero que busques patata en YouTube.", "¿Puedes abrir YouTube y buscar patata?"]:
            with self.subTest(t=t):
                self.assertEqual(s.ordenar(t),[Tarea("sitio","youtube","patata")])
        self.assertEqual(s.ordenar("Lumbre, YouTube.")[0].ruta,"aclarar")
        ps.actual.nombre="Lumry"
        self.assertEqual(s.ordenar("Lumry, abre YouTube y busca patata.")[0].consulta,"patata")
        for t in ["No. Quiero que busques patata en YouTube.", "Si te digo que busques patata en YouTube, ¿qué haces?",
                  "Dime cómo buscar patata en YouTube.","Nunca busques patata en YouTube."]:
            self.assertEqual(s.ordenar(t)[0].ruta,"chat")
    def test_catalogo(self):
        with patch.object(ps,"inventario",return_value=[dict(modelKey=ps.VISION,displayName="Uno"),dict(modelKey="dos",displayName="Dos")]):
            self.assertEqual(ps.catalogo(),{ps.VISION:"Uno","dos":"Dos"})
        self.assertEqual(set(ps.BASE),set(ps.TITULOS))
        self.assertEqual(set(ps.AYUDA),set(ps.BASE))
    def test_nombre(self):
        self.assertFalse(ps.clave_valida("../carpeta"))
        self.assertFalse(ps.clave_valida("-otro"))
        self.assertNotEqual(ps.alias("uno"),ps.alias("dos"))
        self.assertEqual(ps.alias(ps.VISION),local.MODEL)

if __name__=="__main__":unittest.main()
