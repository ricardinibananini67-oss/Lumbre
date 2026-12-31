"""Pruebas locales de planificación. Solo se ejecutan las tres plantillas propias."""
import json
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

import perfiles
import proyectos as p
import lumbre

GASTOS="Crea un proyecto en Python para guardar gastos en CSV con resumen mensual por categoría."
MARCOS="Hazme un proyecto de Python para cotizar marcos de ventanas con precio por metro e IVA."
STOCK="Proyecto en Python de inventario con entradas y salidas, historial JSON y exportación a CSV."
CONVERTIR="Crea un proyecto en Python para convertir de Celsius a Fahrenheit."
JAVA="Un proyecto en Java para contar vocales con acentos."
PLACA="Crea un proyecto para el ESP32 que encienda un led, sin compilar ni subir."

class Proyectos(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(prefix="lumbre-prueba-")
        self.addCleanup(temp.cleanup)
        self.base=Path(temp.name)/"proyectos"
        self.enterContext(patch.object(p,"BASE",self.base))
        self.enterContext(patch.object(perfiles,"actual",perfiles.Config()))
        self.enterContext(patch.object(perfiles,"usados",[]))
        self.enterContext(patch.object(lumbre,"stop",threading.Event()))
        self.enterContext(patch.object(p,"modelo",Mock()))
        self.enterContext(patch.object(p,"preguntar",side_effect=AssertionError("Modelo no previsto")))
        self.stop=lumbre.stop
        self.ref=""
        self.etapa=""
        self.eventos=[]
        self.permiso=Mock(return_value=True)

    def enviar(self,k,x="",**kw):
        self.eventos.append((k,x,kw))
        if k=="project":
            self.ref=kw["ref"]
            self.etapa=kw["stage"]

    def decir(self,txt,modo="chat",nivel="ask"):
        self.eventos.clear()
        pet=dict(mode=modo,permission=nivel,project=self.ref,text=txt)
        with patch.object(lumbre,"send",self.enviar),patch.object(lumbre,"permiso",self.permiso),\
             patch.object(lumbre.dialog,"resolver",side_effect=AssertionError("Derivación inesperada")):
            lumbre.run(pet)
        return "\n".join(x for k,x,_ in self.eventos if k=="result")

    def test_separar_plan_y_creacion(self):
        for modo in ("chat","reply","projects"):
            for txt in (GASTOS,STOCK,MARCOS,CONVERTIR,JAVA,PLACA):
                with self.subTest(modo=modo,txt=txt):
                    self.ref=""
                    self.decir(txt,modo)
                    self.assertEqual(self.etapa,"plan")
                    self.assertIn(txt,self.ref)
                    self.assertFalse(self.base.exists())
        self.permiso.assert_not_called()
        p.preguntar.assert_not_called()

    def test_aclaracion_una_vez(self):
        for modo in ("chat","reply","projects"):
            self.ref=""
            self.assertIn("¿",self.decir("Quiero una app sencilla",modo))
            for turno in ("tú elige","Crea un proyecto","Hazme un proyecto en Python","Proyecto en Java"):
                respuesta=self.decir(turno,modo)
                self.assertNotIn("¿",respuesta)
                self.assertEqual(self.etapa,"paused")
            self.decir(GASTOS,modo)
            self.assertEqual(self.etapa,"plan")
            self.assertNotIn("elige",self.ref)
        self.assertFalse(self.base.exists())

    def test_aclaracion_completa(self):
        for uno,dos in [("Un proyecto para sumar dos números","Python"),
                        ("Haz un proyecto de Python","Para sumar dos números")]:
            self.ref=""
            self.assertIn("¿",self.decir(uno))
            self.decir(dos)
            self.assertEqual(self.etapa,"plan")
            self.assertIn("sumar",self.ref)

    def test_no_inventar_lenguaje(self):
        for t in ("Un proyecto en Java y Python para gestionar turnos","Crea un proyecto en JavaScript para llevar gastos"):
            self.ref=""
            self.assertIn("lenguaje",self.decir(t))
            self.assertEqual(self.etapa,"clarify")

    def test_ampliar_plan(self):
        self.decir(GASTOS)
        self.decir("Añade un filtro por fecha y una interfaz")
        self.assertEqual(self.etapa,"plan")
        self.assertIn(GASTOS,self.ref)
        self.assertIn("filtro por fecha",self.ref)
        self.assertIn("Interfaz",str(self.eventos))
        self.assertIn("REVISION.md",str(self.eventos))
        self.assertFalse(self.base.exists())

    def test_planeacion_sin_archivos(self):
        for txt in ("Solo planea un proyecto de inventario con filtros","No crees archivos. Solo planea un programa en Python para sumar precios.",GASTOS+" Solo el plan."):
            self.ref=""
            self.decir(txt)
            self.assertEqual(self.etapa,"only")
            self.assertIn("plan vigente",self.decir("Crear archivos"))
            with self.assertRaises(p.Aviso):
                p.construir(p.planear(txt),"",self.enviar,self.stop)
        self.permiso.assert_not_called()
        self.assertFalse(self.base.exists())

    def test_prevenir_accidente(self):
        for t in ("cancela","mejor no","No quiero crear archivos", "Solo el plan"):
            self.decir(GASTOS)
            self.decir(t)
            self.assertFalse(self.ref)
            self.assertIn("plan vigente",self.decir("Crear archivos"))
        self.decir(STOCK)
        self.assertIn("Crear archivos",self.decir("hazlo"))
        self.assertFalse(self.base.exists())
        self.permiso.assert_not_called()

    def test_pedido_ajeno_descarta(self):
        self.decir(STOCK)
        self.assertFalse(p.gestionar(dict(mode="chat",permission="ask",project=self.ref),
                        "Abre la calculadora","ask",self.enviar,self.permiso,self.stop))
        self.assertFalse(self.ref)

    def test_cambio_de_modo_modelo_permiso_vencimiento(self):
        for motivo in ("reply","modelo","nivel","tiempo"):
            self.decir(GASTOS)
            if motivo=="modelo":perfiles.actual.modelo+="-otro"
            if motivo=="tiempo":
                mem=json.loads(self.ref)
                mem[-1]-=901
                self.ref=json.dumps(mem)
            self.assertIn("plan vigente",self.decir("Crear archivos","reply" if motivo=="reply" else "chat",
                "full" if motivo=="nivel" else "ask"))
        self.permiso.assert_not_called()
        self.assertFalse(self.base.exists())

    def test_cancelar_permiso(self):
        self.permiso.return_value=False
        for modo in ("chat","reply","projects"):
            self.decir(STOCK,modo,"full")
            self.assertIn("cancelada",self.decir("Crea el proyecto.",modo,"full"))
            self.assertIn(STOCK,self.permiso.call_args.args[-1])
        self.assertEqual(self.permiso.call_count,3)
        self.assertFalse(self.base.exists())

    def test_permisos_cancelacion_durante(self):
        self.decir(MARCOS)
        self.permiso.side_effect=lambda *a:(self.stop.set() or True)
        self.decir("Crear archivos")
        self.assertFalse(self.base.exists())

    def test_crear_y_verificar_sin_duplicar(self):
        ids=set()
        for modo,txt,n in (("chat",MARCOS,4),("reply",GASTOS,4),("projects",STOCK,5)):
            self.decir(txt,modo)
            self.assertIn(f"Verifiqué {n}",self.decir("Crea el proyecto",modo))
            self.assertEqual(self.etapa,"ready")
            ids.add(self.ref)
            self.assertIn(str(n)+" de "+str(n),self.decir("Crear archivos",modo))
            self.assertIn(self.ref,self.decir("Mis proyectos",modo))
        self.assertEqual(len(ids),3)
        self.assertEqual(len(list(self.base.iterdir())),3)
        self.assertEqual(self.permiso.call_count,3)
        p.preguntar.assert_not_called()

    def parcial(self,txt,n):
        def interrumpir(k,x,**kw):
            self.enviar(k,x,**kw)
            if k=="progress" and kw["value"]==n and (n==0 or x.startswith("Verificado")):
                self.stop.set()
        p.construir(p.planear(txt),"",interrumpir,self.stop)
        self.stop.clear()
        ident=self.ref
        self.assertEqual(len(p.inspeccion(ident)[1]),n)
        return ident

    def test_reanudacion_cada_frontera(self):
        for txt in (GASTOS,MARCOS,STOCK):
            for n in range(len(p.planear(txt).archivos)):
                with self.subTest(txt=txt,n=n):
                    ident=self.parcial(txt,n)
                    folder=p.carpeta(ident)
                    previo={a:(a.read_bytes(),a.stat().st_mtime_ns) for a in folder.iterdir()}
                    self.ref=""
                    self.assertIn("Verifiqué",self.decir("Reanudar proyecto "+ident))
                    self.assertEqual(self.etapa,"ready")
                    for a,original in previo.items():
                        self.assertEqual((a.read_bytes(),a.stat().st_mtime_ns),original)

    def test_recibo_con_borrador_residual(self):
        ident=self.parcial(MARCOS,1)
        folder=p.carpeta(ident)
        plan,hechos,_=p.inspeccion(ident)
        ruta=folder/hechos[0]
        pendiente=folder/".pendiente-1"
        paquete=p.paquete_pendiente(ruta,ruta.read_bytes())
        pendiente.write_bytes(paquete)
        self.assertEqual(p.inspeccion(ident)[1],hechos)
        self.assertEqual(pendiente.read_bytes(),paquete)
        self.assertIn("Verifiqué",self.decir("Reanudar proyecto "+ident))
        self.assertFalse(pendiente.exists())

    def test_recibo_con_borrador_residual_alterado(self):
        ident=self.parcial(MARCOS,1)
        folder=p.carpeta(ident)
        pendiente=folder/".pendiente-1"
        pendiente.write_bytes(b"registro alterado")
        self.assertEqual(len(p.inspeccion(ident)[1]),1)
        self.decir("Reanudar proyecto "+ident)
        self.assertEqual(pendiente.read_bytes(),b"registro alterado")
    def test_recibos_residuales_variantes(self):
        for orden in ("Reanuda proyecto ", "Continua el proyecto "):
            for n in (1,2):
                with self.subTest(orden=orden,n=n):
                    ident=self.parcial(MARCOS,n)
                    folder=p.carpeta(ident)
                    hechos=p.inspeccion(ident)[1]
                    for i,nombre in enumerate(hechos,1):
                        ruta=folder/nombre
                        (folder/f".pendiente-{i}").write_bytes(p.paquete_pendiente(ruta,ruta.read_bytes()))
                    self.assertIn("Verifiqué",self.decir(orden+ident))
                    self.assertFalse(list(folder.glob(".pendiente-*")))
    def test_rechazar_cambio_usuario(self):
        ident=self.parcial(STOCK,1)
        ruta=p.carpeta(ident)/"almacen.py"
        ruta.write_text("personal = 8","utf-8")
        self.assertIn("Cambió",self.decir("Reanuda proyecto "+ident))
        self.assertEqual(ruta.read_text("utf-8"),"personal = 8")
        self.assertFalse(ruta.with_name("archivos.py").exists())
        self.permiso.assert_not_called()

    def test_archivo_sin_recibo(self):
        ident=self.parcial(MARCOS,1)
        ruta=p.carpeta(ident)/"principal.py"
        ruta.write_bytes(b"reserva")
        self.assertIn("sin un registro",self.decir("Reanudar proyecto "+ident))
        self.assertEqual(ruta.read_bytes(),b"reserva")

    def test_datos_corruptos(self):
        for archivo in (".lumbre.json",".paso-1.json"):
            ident=self.parcial(STOCK,1)
            (p.carpeta(ident)/archivo).write_bytes(b"{")
            with self.assertRaises(p.Aviso):p.inspeccion(ident)
            self.assertIn("Requiere revisión",p.recientes())
        for peligro in ("../personal","..","x"*12,"12",r"\..\proyecto","C:/datos"):
            with self.assertRaises(p.Aviso):p.carpeta(peligro)

    def test_borrador_modelo_distinto(self):
        ident=self.parcial(JAVA,0)
        perfiles.actual.modelo="distinto"
        self.assertIn("modelo cambió",self.decir("Reanudar proyecto "+ident))
        self.assertEqual(p.inspeccion(ident)[1],[])
        self.permiso.assert_not_called()
        p.modelo.assert_not_called()
        p.preguntar.assert_not_called()

    def test_dos_intentos_maximo(self):
        self.decir(CONVERTIR)
        p.preguntar.side_effect=["def x(","def x(","def convertir(c): return c*9/5+32"]
        self.assertIn("sintaxis",self.decir("Crear archivos"))
        self.assertEqual(p.preguntar.call_count,2)
        self.assertEqual(p.inspeccion(self.ref)[1],[])
        self.assertIn("Verifiqué",self.decir("Reanudar proyecto"))
        self.assertIn("32",p.preguntar.call_args.args[1])
        self.assertNotIn("212",p.preguntar.call_args.args[1])

    def test_codigo_estatico(self):
        for nombre,ejemplo in [("principal.py","x="),("principal.py","# nada"),
                    ("Main.java","class Otro { static void main(){} }"),("a.ino","// void setup(){} \nvoid loop(){}")]:
            with self.assertRaises(p.Aviso):p.validar(nombre,ejemplo)
        p.preguntar.side_effect=['public class Main { public static void main(String[] args){String v="aeiouáéíóú";} }',"void setup(){}\nvoid loop(){}"]
        for texto,nombre in ((JAVA,"Main.java"),(PLACA,"proyecto.ino")):
            self.decir(texto)
            self.assertIn("Verifiqué",self.decir("Crear archivos"))
            archivos=p.inspeccion(self.ref)[1]
            self.assertEqual(archivos[0],p.nombre_real(nombre,self.ref))
            self.assertIn("REVISION.md",archivos)
            self.assertIn(texto,(p.carpeta(self.ref)/"LEEME.md").read_text("utf-8"))

    def test_rechazar_limites_inventados(self):
        plan=p.planear(CONVERTIR)
        for entrada in ("def f(c): return c*9/5 + 32 if -1000<=c<=1000 else None","def f(c): return c*9/5"):
            with self.assertRaises(p.Aviso):p.comprobar_requisitos(plan,entrada)
        p.comprobar_requisitos(plan,"def f(c): return c*1.8+32")
        self.assertNotIn("temperatura",p.requisitos_codigo(CONVERTIR+" Solo entre 0 y 100."))

    def test_errores_internos_java(self):
        for interior in ("int i = -*-;","if(vocales.indexOf letra != -1){i++;}",""):
            with self.assertRaises(p.Aviso):
                p.validar("Main.java","public class Main{ public static void main(String[] args){"+interior+"} }")
        self.assertIn("acentos",p.requisitos_codigo("Cuenta vocales con y sin tilde"))
        self.assertNotIn("acentos",p.requisitos_codigo("Cuenta vocales sin tilde"))

    def test_java_recibe_fragmento_para_reparar(self):
        fuente='public class Main { public static void main(String[] a){\nint i = -*-;\nSystem.out.println(i);\n} }'
        p.preguntar.side_effect=[fuente,"Main.java\n"+fuente.replace("-*-","123")]
        self.decir("Crea un proyecto Java que muestre 123")
        self.assertIn("Verifiqué",self.decir("Crea el proyecto"))
        self.assertIn("int i = -*-;",p.preguntar.call_args.args[1])
        self.assertNotIn("-*-",(p.carpeta(self.ref)/"Main.java").read_text("utf-8"))

    def test_reintento_con_requisito_especifico(self):
        mal='public class Main { public static void main(String[] args){ String v="aeiouAEIOU"; } }'
        bien=mal.replace("aeiouAEIOU","aeiouAEIOUáéíóúÁÉÍÓÚ")
        with self.assertRaises(p.Aviso):p.comprobar_requisitos(p.planear(JAVA),mal.replace("aeiouAEIOU","áéíóú"))
        p.comprobar_requisitos(p.planear(JAVA),mal.replace("String v=", 'String n=Normalizer.normalize(frase,Normalizer.Form.NFD);String v='))
        p.preguntar.side_effect=[mal+" //áéíóú",bien]
        self.decir(JAVA)
        self.decir("Crear archivos")
        self.assertIn("vocales acentuadas",p.preguntar.call_args.args[0])
        self.assertEqual((p.carpeta(self.ref)/"Main.java").read_text("utf-8").strip(),bien)
        self.assertEqual(p.preguntar.call_count,2)

    def test_criterios_proyecto_amplio(self):
        plan=p.planear(STOCK+" Además debe filtrar por nombre, editar y mostrar una interfaz.")
        self.assertTrue(plan.externo)
        detalle=plan.mostrar()
        self.assertLess(detalle.index("Datos"),detalle.index("Consulta"))
        self.assertLess(detalle.index("Consulta"),detalle.index("Interfaz"))
        self.assertIn("cancelar",detalle)
        self.assertIn("ambiguo",detalle)

    def ejecutar_plantilla(self,folder,archivo,entrada=""):
        codigo=f"import os,sys,runpy;sys.path.insert(0,os.getcwd());runpy.run_path('{archivo}',run_name='__main__')"
        r=subprocess.run([sys.executable,"-I","-B","-X","utf8","-c",codigo],cwd=folder,
            input=entrada,capture_output=True,encoding="utf-8",timeout=12)
        self.assertEqual(r.returncode,0,r.stderr)
        return r.stdout+r.stderr

    def test_variaciones_y_ortografia(self):
        for texto in ("puedez hazer un proyecto zencillo para llevar miz gaztoz en python en czv cada mez",
                      "Puedes crearme una app para llevar los gastos en CSV cada mes con Python",
                      "Quiero que me armes un proyecto en Python con gastos CSV y resumen mensual",
                      "Vamos a hacer un proyecto en Python de gastos mensuales en CSV"):
            self.ref=""
            self.decir(texto)
            self.assertEqual(self.etapa,"plan")
            self.assertIn(texto,self.ref)
            self.assertEqual(p.planear(texto).tipo,"gastos")
        for texto in ("Crea un proyecto en Python para hacer algo","Crea un proyecto con Python sin tocar mis archivos",
                      "Haz un proyecto de Python... lo que quieras","Quiero un proyecto sencillo para mi taller",
                      "Haz un proyecto en Java no hagas nada todavía","Solo planea algo"):
            self.ref=""
            self.decir(texto)
            self.assertEqual(self.etapa,"clarify",texto)

    def test_sin_guardar(self):
        for texto in ("Solo el plan para un proyecto en Java para contar letras",STOCK+" Sin guardar nada.",
                      GASTOS+" Zin crear archivoz.",MARCOS+" Sin hacer cambios."):
            self.ref=""
            self.decir(texto)
            self.assertEqual(self.etapa,"only",texto)
            self.decir("Crear archivos")
        self.assertFalse(self.base.exists())

    def test_marcos_unidades(self):
        for unidad,corto,datos in [("metros","m","1.2\n1.5"),("centímetros","cm","120\n150"),("mm","mm","1200\n1500")]:
            plan=p.planear(MARCOS+" Medidas en "+unidad)
            self.assertEqual(plan.tipo,"ventanas")
            self.assertIn("alto en "+corto,plan.alcance)
            p.construir(plan,"",self.enviar,self.stop)
            resultado=self.ejecutar_plantilla(p.carpeta(self.ref),"principal.py",datos+"\n2\n100\n16\n")
            self.assertIn("Ancho en "+corto,resultado)
            self.assertIn("1252.80",resultado)
            self.assertIn("10.800",resultado)
        for extra in ("en pulgadas","con herrajes","con vidrio","triangulares","con mano de obra"):
            self.assertTrue(p.planear(MARCOS+" "+extra).externo)

    def test_plantillas_pruebas_y_consola(self):
        for txt,tipo,entrada,salida in (
            (GASTOS,"gastos","1\n2026-12-25\nCafé\n120.40\n1\n2026-12-03\nCafé\n10.05\n2\n2026-12\n0\n","130.45"),
            (MARCOS,"ventanas","1.2\n1.5\n2\n100\n16\n","1252.80"),
            (STOCK,"inventario","1\n2026-09-01\nPerfil\n8\n2\n2026-09-02\nPerfil\n3\n3\n0\n","Perfil · 5")):
            with self.subTest(tipo=tipo):
                plan=p.planear(txt)
                self.assertEqual(plan.tipo,tipo)
                p.construir(plan,"",self.enviar,self.stop)
                folder=p.carpeta(self.ref)
                for nombre,_ in plan.archivos:
                    if nombre.endswith(".py"):
                        fuente=(p.PLANTILLAS/tipo/nombre).read_text("utf-8")
                        self.assertEqual((folder/nombre).read_text("utf-8"),fuente)
                self.assertIn("OK",self.ejecutar_plantilla(folder,"pruebas.py"))
                self.assertIn(salida,self.ejecutar_plantilla(folder,"principal.py",entrada))

if __name__=="__main__":
    unittest.main()

