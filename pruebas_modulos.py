"""Regresiones de proyectos libres. Solo se inspecciona el código generado."""
import json
import subprocess
import sys
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch, Mock

import lumbre
import perfiles
import proyectos as p
import modulos
from pruebas_proyectos import GASTOS, MARCOS, STOCK

AGENDA="Crea un proyecto desde cero en Python para registrar turnos de un taller, guardar en JSON y buscar por cliente. Añade pruebas."
LOGICA='''def turno(cliente, fecha):
    """Devuelve un dict con cliente y fecha."""
    if not cliente or not fecha:
        raise ValueError("Faltan datos")
    return {"cliente": cliente, "fecha": fecha}
'''
DATOS='''import json
from pathlib import Path
def guardar(ruta, turnos):
    Path(ruta).write_text(json.dumps(turnos), encoding="utf-8")

def leer(ruta):
    return json.loads(Path(ruta).read_text(encoding="utf-8")) if Path(ruta).exists() else []
'''
CONSULTA='''def buscar(turnos, cliente):
    return [t for t in turnos if t["cliente"]==cliente]
'''
INICIO='''import logica
from datos import guardar, leer
import consultas as q
def main():
    ruta="turnos.json"
    lista=leer(ruta)
    cliente=input()
    lista.append(logica.turno(cliente, fecha=input()))
    guardar(ruta,lista)
    print(q.buscar(lista,cliente))

if __name__=="__main__":
    main()
'''
TEST='''import unittest
import logica
class Casos(unittest.TestCase):
    def test_normal(self):
        self.assertEqual(logica.turno("x","a")["cliente"],"x")
    def test_vacio(self):
        with self.assertRaises(ValueError):
            logica.turno("","")
'''
PIEZAS=[LOGICA,DATOS,CONSULTA,INICIO,TEST]
def fuentes():
    return dict(zip(("logica.py","datos.py","consultas.py","principal.py","pruebas.py"),PIEZAS))

class ProyectosLibres(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(prefix="lumbre-desde-cero-")
        self.addCleanup(temp.cleanup)
        self.base=Path(temp.name)/"nuevos"
        self.enterContext(patch.object(p,"BASE",self.base))
        self.enterContext(patch.object(p,"PLANTILLAS",None))
        self.enterContext(patch.object(perfiles,"actual",perfiles.Config()))
        self.enterContext(patch.object(perfiles,"usados",[]))
        self.enterContext(patch.object(p,"modelo",Mock()))
        self.enterContext(patch.object(p,"preguntar",side_effect=AssertionError("Solo debe planear")))
        self.stop=threading.Event()
        self.enterContext(patch.object(lumbre,"stop",self.stop))
        self.permiso=Mock(return_value=True)
        self.estado={}
        self.eventos=[]

    def enviar(self,k,x="",**kw):
        self.eventos.append((k,x,kw))
        if k=="project":self.estado=kw

    def pedir(self,t,modo="projects"):
        self.eventos=[]
        with patch.object(lumbre,"send",self.enviar),patch.object(lumbre,"permiso",self.permiso),\
                patch.object(lumbre.dialog,"resolver",side_effect=AssertionError("Se perdió el proyecto")):
            lumbre.run(dict(mode=modo,permission="ask",text=t,project=self.estado.get("ref","")))
        return "\n".join(x for k,x,_ in self.eventos if k=="result")

    def plan(self,modo="projects"):
        self.assertEqual(self.estado["stage"],"plan")
        return p.planear(p.restaurar(self.estado["ref"],"ask",modo)[1])

    def test_vago_no_inventa(self):
        for inicial in ("Quiero un proyecto en Python desde cero","Crea un proyecto en Python que me ayude con unas cosas",
                       "Haz un proyecto en Python para organizar algo","En Python hazme algo para mi negocio",
                       "Un proyecto en Python para lo de ayer","Hazme un proyecto nuevo, tú sabrás",
                       "Quiero algo en Python con varios módulos y pruebas","Un proyecto nuevo para mi empresa en Python",
                       "Haz un proyecto en Python, pero desde cero","Haz un proyecto de Python desde cero para hacer lo mismo que ayer",
                       "Quiero un proyecto nuevo, de algo muy sencillo en Python","Quiero que me hagas una aplicación desde cero en Python",
                       "Un proyecto para mi taller, en Python, que esté completo y funcione bien"):
            with self.subTest(inicial=inicial):
                self.estado={}
                self.assertIn("qué debe hacer",self.pedir(inicial).lower())
                self.assertNotIn("¿",self.pedir("Como tú quieras"))
                self.assertEqual(self.estado["stage"],"paused")
                self.assertNotIn("¿",self.pedir("No sé"))
        self.assertFalse(self.base.exists())
        self.permiso.assert_not_called()

    def test_vago_a_preciso(self):
        for modo in ("reply","chat","projects"):
            self.estado={}
            self.assertIn("¿",self.pedir("Crea un proyecto desde cero en Python",modo))
            self.pedir("Para administrar turnos, encontrar por cliente y guardar en JSON",modo)
            self.assertEqual(self.plan(modo).tipo,"modular")
            self.assertIn("datos.py",dict(self.plan(modo).archivos))

    def test_cambio_de_tema(self):
        self.pedir("Quiero un proyecto en Python para mi taller")
        self.pedir("Abre YouTube")
        self.assertEqual(self.estado["stage"],"clear")
        self.assertIn("plan vigente",self.pedir("Crear archivos"))
        self.permiso.assert_not_called()

    def test_plan_independiente_de_plantillas(self):
        for txt in (GASTOS,MARCOS,STOCK):
            for pref in ("Desde cero","Sin plantillas","Por módulos","sin usar ninguna plantilla"):
                with self.subTest(txt=txt,pref=pref):
                    self.estado={}
                    self.pedir(txt+" "+pref)
                    self.assertEqual(self.plan().tipo,"modular")
                    self.assertIn("logica.py",dict(self.plan().archivos))
        self.assertFalse(self.base.exists())
        p.preguntar.assert_not_called()

    def test_desde_cero_posterior(self):
        self.pedir(MARCOS)
        self.assertEqual(self.plan().tipo,"ventanas")
        self.pedir("Desde cero")
        self.assertEqual(self.plan().tipo,"modular")
        self.assertIn(MARCOS,self.plan().pedido)
        self.assertFalse(self.base.exists())

    def test_rectificar_sin_perder_objetivo(self):
        for frase in ("Cambia CSV por JSON","Mejor JSON en vez de CSV","Prefiero JSON","Cambia de CSV a JSON",
                      "Por cierto, usa JSON en vez de CSV","Guárdalo en JSON en vez de CSV"):
            self.estado={}
            self.pedir("Un proyecto en Python desde cero para guardar pedidos en CSV y filtrar por cliente","reply")
            self.pedir(frase,"reply")
            plan=self.plan("reply")
            self.assertIn("JSON",plan.pedido)
            self.assertNotIn("CSV",plan.pedido)
            self.assertIn("pedidos",plan.pedido)
            self.pedir("Mejor en Java","reply")
            self.assertEqual(self.plan("reply").lenguaje,"Java")
            self.assertIn("filtrar por cliente",self.plan("reply").pedido)
        self.permiso.assert_not_called()

    def test_quitar_exportacion(self):
        self.pedir("Una agenda en Python desde cero para registrar turnos con almacenamiento en JSON")
        self.pedir("Agrega exportación CSV")
        self.pedir("Perdón, sin exportar")
        plan=self.plan()
        self.assertIn("turnos",plan.pedido)
        self.assertIn("JSON",plan.pedido)
        self.assertNotIn("CSV",plan.pedido)
        self.assertNotIn("archivo exportado",plan.mostrar())
        self.assertNotIn("Salida",plan.mostrar())

    def test_no_eliminar_anterior_ambiguo(self):
        self.pedir("Crea un proyecto Python desde cero para guardar turnos en JSON y exportar en CSV")
        self.assertIn("varios formatos",self.pedir("Mejor SQLite"))
        self.assertIn("plan vigente",self.pedir("Crear archivos"))
        self.permiso.assert_not_called()
        self.pedir("Reemplaza JSON por SQLite")
        self.assertIn("turnos",self.plan().pedido)
        self.assertIn("SQLite",self.plan().pedido)
        self.assertNotIn("JSON",self.plan().pedido)

    def test_recuperar_tras_duda(self):
        for modo in ("reply","chat","projects"):
            self.estado={}
            self.pedir("Proyecto en Python desde cero para mi taller",modo)
            self.pedir("No sé",modo)
            self.assertEqual(self.estado["stage"],"paused")
            self.pedir("Para registrar pedidos en JSON",modo)
            self.assertEqual(self.plan(modo).lenguaje,"Python")
            self.assertIn("pedidos",self.plan(modo).pedido)
            self.pedir("Mejor que no guarde nada",modo)
            self.assertEqual(self.estado["stage"],"only")
            self.pedir("Crear archivos",modo)
            self.permiso.assert_not_called()

    def test_datos_y_consulta_independientes(self):
        plan=p.planear(AGENDA)
        for n in ("datos.py","consultas.py"):
            _,pedido=modulos.encargo(plan,n,fuentes())
            self.assertNotIn("usar import",pedido)
            self.assertIn("('cliente', 'fecha')",pedido)
        _,pedido=modulos.encargo(plan,"principal.py",fuentes())
        self.assertIn("usar import logica",pedido)
        self.assertIn("buscar(turnos, cliente)",pedido)

    def test_grupo_de_archivos_por_objetivo(self):
        for pedido,objetivos in (("validar contraseñas sin guardarlas",[]),("clasificar distancias y crear pruebas",["pruebas.py"]),
                     ("anotar turnos con persistencia JSON",["datos.py"]),
                     ("registrar tiempos en CSV y calcular promedios por equipo, con pruebas",["datos.py","consultas.py","pruebas.py"])):
            plan=p.planear("Proyecto en Python desde cero para "+pedido)
            self.assertEqual(set(dict(plan.archivos)),set(objetivos)|{"logica.py","principal.py","LEEME.md","REVISION.md"},pedido)

    def test_corregir_argumento_y_finalizar(self):
        p.preguntar.side_effect=PIEZAS[:3]+[INICIO.replace(", fecha=input()",""),INICIO,TEST]
        self.pedir(AGENDA)
        res=self.pedir("Crear archivos")
        self.assertIn("Verifiqué 7",res)
        self.assertEqual(self.estado["stage"],"ready")
        self.assertEqual(p.preguntar.call_count,6)
        self.assertIn("turno(cliente, fecha)",p.preguntar.call_args_list[3].args[1])
        self.assertIn("Llamada incorrecta",p.preguntar.call_args_list[4].args[0])
        self.assertIn("turno(cliente, fecha)",(p.carpeta(self.estado["ref"])/"REVISION.md").read_text("utf-8"))
        self.assertEqual(self.permiso.call_count,1)

    def test_detectar_errores_contratos(self):
        prev=dict(list(fuentes().items())[:3])
        for mal in (INICIO.replace("guardar,","eliminar,"),INICIO.replace("q.buscar","q.lista"),
                    INICIO.replace("guardar(ruta,lista)","guardar(ruta)"),INICIO.replace("fecha=input()","dia=input()"),
                    INICIO.replace("input()","indefinido"),INICIO.replace("import logica","import numpy\nimport logica"),
                    INICIO.replace("import logica","import principal\nimport logica"),INICIO.replace("if __name__","if True and __name__"),
                    INICIO.replace("print(q.buscar(lista,cliente))","print(lista)")):
            with self.assertRaises(p.Aviso):modulos.revisar(p.planear(AGENDA),"principal.py",mal,prev)
        for mal in ("def algo():\n    pass\n","def algo():\n    return open('datos.txt')\n","print(input())"):
            with self.assertRaises(p.Aviso):modulos.revisar(p.planear(AGENDA),"logica.py",mal,{})
        with self.assertRaises(p.Aviso):modulos.revisar(p.planear(AGENDA),"pruebas.py",TEST.split("    def test_vacio")[0],prev)

    def test_reanudar_en_cualquier_archivo(self):
        for indice in range(7):
            self.estado={}
            def parcial(k,x="",**kw):
                self.enviar(k,x,**kw)
                if k=="progress" and kw["value"]==indice and x.startswith("Preparando"):self.stop.set()
            p.preguntar.side_effect=list(PIEZAS)
            p.preguntar.reset_mock()
            p.construir(p.planear(AGENDA),"",parcial,self.stop)
            ident=self.estado["ref"]
            self.assertEqual(len(p.inspeccion(ident)[1]),indice)
            self.stop.clear()
            self.estado={}
            self.assertIn("Verifiqué 7",self.pedir("Reanudar proyecto "+ident))
            self.assertEqual(p.preguntar.call_count,5)
            self.assertEqual(self.estado["stage"],"ready")

    def test_fallo_aislado_reanuda(self):
        p.preguntar.side_effect=[LOGICA,DATOS,CONSULTA,INICIO.replace("q.buscar","q.falsa"),INICIO.replace("q.buscar","q.falsa")]
        self.pedir(AGENDA)
        self.assertIn("no ofrece",self.pedir("Crear archivos"))
        ident=self.estado["ref"]
        self.assertEqual(self.estado["stage"],"resume")
        self.assertEqual(len(p.inspeccion(ident)[1]),3)
        self.assertFalse((p.carpeta(ident)/"principal.py").exists())
        p.preguntar.side_effect=[INICIO,TEST]
        self.assertIn("Verifiqué 7",self.pedir("Reanuda proyecto"))
        self.assertEqual(p.preguntar.call_count,7)

    def interrumpir_escritura(self,indice,antes=False):
        self.estado={}
        nombre=p.planear(AGENDA).archivos[indice][0]
        guardar=p.escribir_nuevo
        def corte(ruta,contenido):
            if antes and ruta.name==nombre:raise OSError("Corte antes de escribir")
            guardar(ruta,contenido)
            if not antes and ruta.name==nombre:raise OSError("Corte antes del recibo")
        p.preguntar.reset_mock()
        p.preguntar.side_effect=list(PIEZAS)
        self.pedir(AGENDA)
        with patch.object(p,"escribir_nuevo",corte):self.pedir("Crear archivos")
        ident=self.estado["ref"]
        self.estado={}
        return ident,p.carpeta(ident)/nombre

    def test_corte_entre_archivo_y_recibo(self):
        for indice in range(7):
            with self.subTest(indice=indice):
                ident,ruta=self.interrumpir_escritura(indice)
                anterior=ruta.read_bytes(),ruta.stat().st_mtime_ns
                self.assertIn("Verifiqué 7",self.pedir("Reanudar proyecto "+ident))
                self.assertEqual(anterior,(ruta.read_bytes(),ruta.stat().st_mtime_ns))
                self.assertEqual(p.preguntar.call_count,5)
                self.assertFalse(list(ruta.parent.glob(".pendiente-*")))

    def test_corte_antes_de_publicar(self):
        ident,ruta=self.interrumpir_escritura(2,antes=True)
        self.assertFalse(ruta.exists())
        self.assertIn("Verifiqué 7",self.pedir("Reanuda proyecto "+ident))
        self.assertEqual(ruta.read_text("utf-8"),CONSULTA)
        self.assertEqual(p.preguntar.call_count,5)

    def test_corte_y_edicion_externa(self):
        ident,ruta=self.interrumpir_escritura(1)
        ruta.write_bytes(b"# conservar\n")
        self.permiso.reset_mock()
        self.assertIn("Cambió",self.pedir("Reanuda proyecto "+ident))
        self.assertEqual(ruta.read_bytes(),b"# conservar\n")
        self.permiso.assert_not_called()
        self.assertFalse((ruta.parent/".paso-2.json").exists())

    def test_corte_sin_autorizacion(self):
        ident,ruta=self.interrumpir_escritura(1)
        self.permiso.return_value=False
        for frase in ("Revisar proyecto "+ident,"Mis proyectos","Reanudar proyecto "+ident):
            self.pedir(frase)
            self.assertFalse((ruta.parent/".paso-2.json").exists())
        self.assertEqual(p.preguntar.call_count,2)

    def test_recuperacion_rechaza_registro_adulterado(self):
        ident,ruta=self.interrumpir_escritura(0,antes=True)
        pendiente=ruta.parent/".pendiente-1"
        pendiente.write_bytes(pendiente.read_bytes()+b"cambio")
        self.permiso.reset_mock()
        self.assertIn("recuperación",self.pedir("Reanuda proyecto "+ident))
        self.assertFalse(ruta.exists())
        self.permiso.assert_not_called()

    def test_cancelar_con_modelo_ocupado(self):
        def cancelar(*args,**kw):
            self.stop.set()
            return LOGICA
        p.preguntar.side_effect=cancelar
        self.pedir(AGENDA)
        self.pedir("Crea el proyecto")
        self.assertEqual(p.inspeccion(self.estado["ref"])[1],[])
        self.assertEqual(p.preguntar.call_count,1)

    def test_version_anterior(self):
        viejo="Proyecto en Python para registrar visitas en JSON"
        plan=p.planear(viejo,legacy=True)
        self.assertEqual(plan.tipo,"borrador")
        ident="123456789abc"
        ruta=p.carpeta(ident)
        ruta.mkdir(parents=True)
        ficha=p.ficha(plan)
        ficha["version"]=1
        (ruta/".lumbre.json").write_text(json.dumps(ficha),"utf-8")
        self.assertEqual(p.inspeccion(ident)[0].tipo,"borrador")
        self.assertEqual(p.planear(viejo).tipo,"modular")

    def test_reparacion_de_firma_simple(self):
        self.assertEqual(modulos.reparar_firma("def calcular base, tasa:\n    return base * tasa\n"),
                         "def calcular(base, tasa):\n    return base * tasa\n")
        for sin_cambio in ("def sumar(a,b):\n    return a+b","def calcular un importe neto:\n    pass","def f x:\n    return ("):
            self.assertEqual(modulos.reparar_firma(sin_cambio),sin_cambio)
        with self.assertRaises(p.Aviso):modulos.revisar(p.planear(AGENDA),"datos.py",DATOS.replace("utf-8","utf- utf-8"),{})

    def test_repeticion_persistente(self):
        self.pedir(AGENDA)
        p.preguntar.side_effect=["def subtotal"+"subtotal"*25+"(x): return x"]*2
        self.assertIn("repitió",self.pedir("Crear archivos"))
        self.assertEqual(p.preguntar.call_count,2)
        self.assertEqual(p.inspeccion(self.estado["ref"])[1],[])

    def test_consulta_no_confunde_desde_cero_con_fecha(self):
        f={"logica.py":LOGICA.replace("def turno(","def crear_registro("),"datos.py":DATOS,
           "consultas.py":"def consultar(registros, cliente=None, desde=None, hasta=None):\n    return registros\n"}
        plan=p.planear(AGENDA)
        codigo=modulos.enlazar(plan,f)
        self.assertIn("consultas.consultar(registros, cliente=",codigo)
        self.assertNotIn("desde=",codigo)
        self.assertNotIn("hasta=",codigo)
        modulos.revisar(plan,"principal.py",codigo,f)
        self.assertIsNone(modulos.enlazar(p.planear(AGENDA+" Incluye una interfaz gráfica."),f))
        f["consultas.py"]="def consultar(registros, cliente=None, fecha=None):\n    return registros\n"
        plan=p.planear("Proyecto Python desde cero con fecha y cliente en JSON, buscar por cliente.")
        codigo=modulos.enlazar(plan,f)
        self.assertNotIn("fecha=",codigo.split("consultas.consultar(")[1])

    def test_no_inventar_campo_ni_operacion(self):
        peticion="Crea un proyecto en Python de préstamos con título, persona y fecha, guardar en JSON."
        self.assertEqual(modulos.solicitados(peticion),("titulo","persona","fecha"))
        with self.assertRaises(p.Aviso):modulos.revisar(p.planear(peticion),"logica.py",LOGICA,{})
        for final in ("promedio ponderado por sensor","máximo y mínimo por sensor","media por técnico","promedio por sensor excepto fallos"):
            self.assertIsNone(modulos.agrupacion("Registra lecturas de humedad por sensor y obtén el "+final))

    def test_salida_del_enlazador_con_datos_artificiales(self):
        # Solo fuentes propias y dos módulos escritos aquí. Ninguna respuesta de LM Studio se ejecuta.
        f={"logica.py":'def crear_registro(sensor, humedad):\n    return {"sensor":sensor,"humedad":humedad}\n',
           "datos.py":DATOS}
        for operacion,valor in (("promedio","30.0"),("suma","60.0"),("mínimo","20.0"),("máximo","40.0")):
            with self.subTest(operacion=operacion), tempfile.TemporaryDirectory() as carpeta:
                plan=p.planear("Proyecto desde cero Python para registrar lecturas de humedad por sensor en JSON y obtener el "+operacion+" por sensor.")
                consulta=modulos.construir_consulta(plan,f)
                self.assertTrue(consulta)
                previos=dict(f,**{"consultas.py":consulta})
                principal=modulos.enlazar(plan,previos)
                modulos.revisar(plan,"consultas.py",consulta,f)
                modulos.revisar(plan,"principal.py",principal,previos)
                for nombre,contenido in dict(previos,**{"principal.py":principal}).items():
                    (Path(carpeta)/nombre).write_text(contenido,encoding="utf-8")
                for entrada in ("1\nA\n20\n1\nB\n67\n1\nA\n40\n0\n","2\n0\n"):
                    codigo="import os,sys,runpy;sys.path.insert(0,os.getcwd());runpy.run_path('principal.py',run_name='__main__')"
                    proc=subprocess.run([sys.executable,"-I","-B","-X","utf8","-c",codigo],cwd=carpeta,
                        input=entrada,encoding="utf-8",capture_output=True,timeout=8)
                    self.assertEqual(proc.returncode,0,proc.stderr)
                self.assertIn("'A': "+valor,proc.stdout)
                self.assertIn("'B': 67.0",proc.stdout)
                self.assertEqual(len(json.loads((Path(carpeta)/"registros.json").read_text("utf-8"))),3)
        p.preguntar.assert_not_called()

if __name__=="__main__":unittest.main()

