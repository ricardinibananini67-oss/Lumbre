"""Pruebas en carpetas propias. El código de ejemplo solo corre dentro de WASI."""
from pathlib import Path
from unittest.mock import patch,Mock
from threading import Event,Thread
import tempfile
import unittest
import acciones
import laboratorio
import local
import lumbre
import manos
import motor
import perfiles
import proyectos as p
import pruebas_modulos as f
import secuencias

class Motor(unittest.TestCase):
    def setUp(self):
        carpeta=tempfile.TemporaryDirectory(prefix="lumbre-lab-")
        self.addCleanup(carpeta.cleanup)
        for nombre in ("ruta","ligero","gpu","contexto","aviso"):
            self.enterContext(patch.object(motor,nombre,None))
        self.ruta=Path(carpeta.name)/"datos.sqlite3"
        motor.activar(self.ruta)
        self.stop=Event()
        self.stop.pausa=Event()
        self.send=Mock()

    def test_memoria(self):
        motor.gestionar("chat","Recuerda mi estilo breve.",self.send)
        self.assertIn("breve",motor.estilo())
        self.assertFalse(motor.gestionar("chat","Recuerda mi estilo ejecutar todo",self.send))
        self.assertFalse(motor.gestionar("reply","Vaciar memoria",self.send))
        motor.proyecto("12abcd34ef90",p.planear(f.AGENDA),3)
        motor.registrar("Python logica.py","contrato")
        self.assertFalse(motor.aprendido("Python logica.py"))
        motor.registrar("Python logica.py","resuelto-contrato")
        motor.activar(self.ruta)
        self.assertIn("campos",motor.aprendido("Python logica.py"))
        self.assertFalse(motor.aprendido("Java Main.java"))
        motor.gpu=(8192,4950)
        self.assertIn("pendiente",motor.informe())
        self.assertNotIn(f.AGENDA,motor.informe())
        motor.gestionar("panel","Vaciar memoria",self.send)
        self.assertFalse(motor.estilo())
        self.assertFalse(motor.aprendido("Python logica.py"))
        self.assertNotIn("12abcd",motor.informe())

    def test_recursos(self):
        aj=lambda: motor.ajustar(16384,1200,[],perfiles.alias)
        motor.gpu=(8192,6400)
        self.assertEqual(aj(),8192)
        motor.gpu=(8192,400)
        self.assertEqual(aj(),4096)
        activos=[dict(modelKey="abc",identifier=perfiles.alias("abc"),sizeBytes=4700000000)]
        self.assertEqual(motor.ajustar(16384,1200,activos,perfiles.alias),8192)
        activos[0]["identifier"]="externo"
        self.assertEqual(motor.ajustar(16384,1200,activos,perfiles.alias),4096)
        motor.gestionar("panel","Modo de juego",self.send)
        motor.activar(self.ruta)
        motor.gpu=()
        self.assertTrue(motor.ligero)
        self.assertEqual(aj(),4096)
        self.assertEqual(motor.ajustar(2048,1200,[],perfiles.alias),2048)
        motor.gestionar("panel","Modo de juego",self.send)
        self.assertEqual(aj(),16384)

    def test_ttl(self):
        motor.gpu=(8192,7100)
        motor.ligero=True
        with patch.object(local,"listo",side_effect=[False,False,True]),patch.object(local,"api"),\
             patch.object(perfiles,"inventario",return_value=[]),patch.object(perfiles,"catalogo",return_value={perfiles.actual.modelo:"local"}),\
             patch.object(local.subprocess,"run") as run:
            local.modelo(self.send)
            args=run.call_args[0][0]
            self.assertEqual(args[args.index("--ttl")+1],"90")
            self.assertEqual(args[args.index("--context-length")+1],"4096")
            self.assertEqual(run.call_count,1)

    def test_limite_de_contexto(self):
        motor.contexto=4096
        cfg=perfiles.Config()
        with patch.object(perfiles,"actual",cfg),patch.object(local,"api") as api:
            cliente=api.return_value.__enter__.return_value
            cliente.post.return_value.raise_for_status.return_value.json.return_value={"choices":[{"message":{"content":"ok"}}]}
            local.preguntar("Prueba","corto")
            prefijo=cliente.post.call_args.kwargs["json"]["messages"][:-1]
            espacio=4096-256-sum(len(m["content"].encode("utf8"))+24 for m in prefijo)-24
            local.preguntar("Prueba","a"*(espacio-800))
            cantidad=cliente.post.call_args.kwargs["json"]["max_tokens"]
            self.assertEqual(cantidad,800)
            self.assertEqual(cfg.contexto_tokens,8192)
            with self.assertRaises(local.Aviso):local.preguntar("Prueba","a"*4300)

    def test_pausa_reanudar(self):
        hechos=[]
        self.stop.pausa.set()
        t=Thread(target=lambda:hechos.append(motor.punto(self.stop)))
        t.start();t.join(.22)
        self.assertFalse(hechos)
        self.stop.pausa.clear()
        t.join(1)
        self.assertEqual(hechos,[True])

    def test_pausa_cancelar(self):
        self.stop.pausa.set()
        self.stop.set()
        self.assertFalse(motor.punto(self.stop))

    def test_dependencias(self):
        a=motor.Avance(motor.plan_proyecto(p.planear(f.AGENDA)),self.send,self.stop)
        with self.assertRaises(local.Aviso):a.antes(2)
        a.antes(0);a.hecho()
        with self.assertRaises(local.Aviso):a.antes(0)
        a.antes(1)
        self.assertIn("datos.py",self.send.call_args.args)

    def test_caso_invalido(self):
        fuente="def calcular(x):\n    if x <= 0:raise ValueError('inválido')\n    return x"
        self.assertIn("x <= 0 con ValueError",f.modulos.contrato_errores(fuente))
        self.assertIn("x <= 0 con ValueError",f.modulos.contrato_errores(fuente.replace("('inválido')","")))
        error="def test_base_cero(self):\n    self.assertTrue(resultado['valido'])"
        with self.assertRaises(local.Aviso):f.modulos.revisar_casos("base y altura positivas",error)
        f.modulos.revisar_casos("base y altura positivas",error.replace("assertTrue","assertFalse"))
        f.modulos.revisar_casos("base positiva o cero",error)

    def test_plan_sin_modelo(self):
        with patch.object(local,"preguntar",side_effect=AssertionError("No consultar al modelo")):
            plan=motor.plan_pantalla("Escribe hola en notas.txt sin guardar",True)
            self.assertIn("Límite · sin guardar",plan)
            self.assertFalse(any("comprobado en disco" in x for x in plan))
            self.assertIn("sin enviar entradas",motor.plan_pantalla("Describe la pantalla",False)[-1])
            with self.assertRaises(local.Aviso):motor.plan_pantalla("Haz algo",True)

    def test_aprendizaje_app(self):
        espera=motor.espera_app("chrome")
        motor.registrar("chrome","sin confirmar")
        motor.activar(self.ruta)
        self.assertGreater(motor.espera_app("chrome"),espera)
        self.assertEqual(motor.espera_app("firefox"),espera)
        for i in range(5):motor.registrar("chrome","inicio normal")
        self.assertEqual(motor.espera_app("chrome"),espera)

    def test_pausa_fisica(self):
        fake=Mock(preguntando=False)
        manos.Manos.interrumpir(fake,"key_down",19,0)
        fake.stop.alternar.assert_called_once()
        fake.kill.trigger.assert_not_called()
        manos.Manos.interrumpir(fake,"mouse_down",None,0)
        fake.kill.trigger.assert_called_once_with("user")

    def test_acciones(self):
        pasos=secuencias.ordenar("Busca videos de miedo en YouTube y luego abre la calculadora")
        self.assertEqual([x.ruta for x in pasos],["sitio","app"])
        with patch.object(manos,"Manos") as mano:
            m=mano.return_value.sesion.return_value.__enter__.return_value
            m.navegar.side_effect=local.Aviso("Falta evidencia")
            salida=secuencias.ejecutar(pasos,"",self.send,self.stop,Mock())
            self.assertIn("paso 1",salida)
            m.programa.assert_not_called()

    def test_lectura(self):
        self.assertEqual(secuencias.ordenar("¿Qué ventana está activa?")[0].ruta,"lectura")
        self.assertFalse(acciones.lectura_local("Lee el texto visible y escríbelo en otra ventana"))
        for respuesta,metodo,n in [(["Lista de pedidos verificados"],"Windows",2),(["","Dirección de prueba"],"OCR",3),(["","",""],None,4)]:
            with patch.object(manos,"Lector") as tipo:
                lector=tipo.return_value
                lector.side_effect=[dict(hwnd=5,title="Prueba")]+[dict(hwnd=5,text=x) for x in respuesta]
                resultado=manos.lectura_breve("texto",self.send,self.stop)
                if metodo:self.assertIn(metodo,resultado)
                else:self.assertIsNone(resultado)
                self.assertEqual(lector.call_count,n)
                lector.close.assert_called_once()

    def test_lectura_protegida(self):
        for datos in ([dict(blocked=True)],[dict(hwnd=3),dict(hwnd=4,text="otra ventana")]):
            with patch.object(manos,"Lector") as tipo:
                tipo.return_value.side_effect=datos
                with self.assertRaises(local.Aviso):manos.lectura_breve("texto",self.send,self.stop)
                tipo.return_value.close.assert_called_once()

    def proyecto(self,arreglo,denegar=False):
        x=f.ProyectosLibres("test_vago_a_preciso")
        self.addCleanup(x.doCleanups)
        x.setUp()
        x.pedir(f.AGENDA)
        error=f.LOGICA.replace('": cliente','": fecha')
        p.preguntar.side_effect=[error]+f.PIEZAS[1:]+[arreglo]
        x.pedir("Crear archivos")
        self.assertTrue(x.estado["lab"])
        anterior=x.estado["ref"]
        folder=p.carpeta(anterior)
        copia={z.name:z.read_bytes() for z in folder.iterdir()}
        x.permiso.return_value=not denegar
        salida=x.pedir("Probar y corregir")
        self.assertEqual(copia,{z.name:z.read_bytes() for z in folder.iterdir()})
        return x,anterior,salida

    def test_corregir_wasi(self):
        x,anterior,salida=self.proyecto(f.LOGICA)
        self.assertIn("Pasaron 2",salida)
        self.assertNotEqual(x.estado["ref"],anterior)
        nueva=p.carpeta(x.estado["ref"])
        self.assertEqual((nueva/"pruebas.py").read_bytes(),(p.carpeta(anterior)/"pruebas.py").read_bytes())
        self.assertEqual(p.preguntar.call_count,6)
        self.assertIn("caso normal",motor.aprendido("Python logica.py"))
        self.assertIn("Pasaron 2",x.pedir("Probar y corregir"))
        self.assertEqual(p.preguntar.call_count,6)

    def test_fallo_no_publicar_wasi(self):
        x,anterior,salida=self.proyecto(f.LOGICA.replace('": cliente','": "error"'))
        self.assertIn("no pasó",salida)
        self.assertEqual(x.estado["ref"],anterior)
        self.assertEqual(len(list(x.base.iterdir())),1)
        self.assertEqual(p.preguntar.call_count,6)
        self.assertFalse(motor.aprendido("Python logica.py"))

    def test_denegar_wasi(self):
        with patch.object(laboratorio,"probar") as probar:
            x,anterior,salida=self.proyecto(f.LOGICA,True)
            self.assertIn("Cancelé",salida)
            probar.assert_not_called()

    def test_wasi_limites(self):
        fuente={"pruebas.py":"while True:pass"}
        with self.assertRaises(local.Aviso):laboratorio.probar(fuente,self.stop,segundos=.25)
        self.stop.set()
        with self.assertRaises(local.Aviso):laboratorio.probar(fuente,self.stop)
        self.stop.clear()
        with self.assertRaises(local.Aviso):laboratorio.probar({"../x.py":"","pruebas.py":""},self.stop)

    def test_wasi_sin_acceso(self):
        fuentes={"pruebas.py":"""import unittest,os
class T(unittest.TestCase):
    def test_aislado(self):
        self.assertNotIn('USERPROFILE',os.environ)
        with self.assertRaises(OSError):open('/usuario.txt','w')
        with self.assertRaises(OSError):open('/runtime/lib/no_crear.txt','w')
        with self.assertRaises(OSError):open('/runtime/lib/../../usuario.txt')
"""}
        resultado=laboratorio.probar(fuentes,self.stop)
        self.assertTrue(resultado["ok"],resultado)

if __name__=="__main__":unittest.main()

