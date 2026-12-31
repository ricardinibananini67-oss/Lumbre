"""Proyectos por objetivos. Ningún programa de prueba se ejecuta en el anfitrión."""
from pathlib import Path
import ast
import json
import unittest
from unittest.mock import patch,Mock
import motor, modulos, tareas, perfiles, laboratorio, proyectos as p
import pruebas_transferencia as base
from ensayo_tareas import PEDIDOS

CONVERSION=" · ".join(PEDIDOS["conversion"])
REGISTRO=" · ".join(PEDIDOS["parque"])
LOGICA="""def crear_registro(maquina, tecnico, turno, minutos):
    if type(minutos) is not int or minutos <= 0:
        raise ValueError()
    return {"maquina":maquina, "tecnico":tecnico, "turno":turno, "minutos":minutos}
"""
DATOS="""import json
def leer(ruta):
    with open(ruta,encoding='utf-8') as f:
        return json.load(f)
def guardar(ruta,registros):
    with open(ruta,"w",encoding="utf-8") as f:
        json.dump(registros,f)
"""
PRUEBAS="""import logica,unittest
class T(unittest.TestCase):
    def test_registro(self):
        self.assertEqual(logica.crear_registro('a','b','c',2)['minutos'],2)
    def test_invalido(self):
        with self.assertRaises(ValueError):logica.crear_registro('a','b','c',0)
"""
ESCALA="""def centimetros(metros):
    return metros * 100

def milimetros(metros):
    return metros * 1000
"""
CONSOLA="""import logica
def main():
    metros=float(input())
    print(logica.centimetros(metros),logica.milimetros(metros))
if __name__=="__main__":main()
"""

class PorTareas(unittest.TestCase):
    def setUp(self):
        x=base.Transferencia()
        self.addCleanup(x.doCleanups)
        x.setUp()
        self.x=x
        x.aprobar.return_value=True
        self.estado={}
        self.registro=[]

    def enviar(self,k,x="",**kw):
        if k=="project":self.estado.update(kw)
        self.registro.append((k,x))

    def crear(self,plan,fuentes):
        with patch.object(p,"generar",side_effect=lambda plan,n,*a:fuentes.get(n,"# Documento de prueba\n")):
            p.construir(plan,"",self.enviar,self.x.stop)
        return self.estado["ref"]

    def prueba(self,ident):
        self.x.estado={"ref":ident}
        return self.x.decir("Probar y corregir")

    def leer(self,ident):
        src={}
        p.inspeccion(ident,src)
        return src

    def archivos(self,ident):
        return {f.name:(f.read_bytes(),f.stat().st_mtime_ns) for f in p.carpeta(ident).iterdir()}

    def escala(self,src):
        plan=p.planear(CONVERSION)
        return self.crear(plan,{"logica.py":src,"principal.py":CONSOLA,"pruebas.py":tareas.pruebas_de_ejemplos(plan)})

    def test_plan_y_dependencias(self):
        plan=p.planear(REGISTRO)
        pasos=motor.plan_proyecto(plan)
        self.assertEqual(pasos[2].requiere,(0,))
        self.assertEqual(pasos[3].requiere,(0,1,2))
        self.assertEqual(pasos[4].requiere,(0,))
        self.assertEqual(len(modulos.resumenes(plan)),4)
        for n in modulos.resumenes(plan):self.assertIn(n,plan.mostrar())
        self.assertNotIn("suma_minutos_por_tecnico",p.planear(REGISTRO,version=3).mostrar())
        self.assertFalse(modulos.metricas(REGISTRO.replace("por turno","por edificio")))
        self.assertFalse(modulos.metricas(REGISTRO+" Filtrar solo algunas filas."))

    def test_ejemplos_sin_evaluar(self):
        self.assertEqual(len(tareas.ejemplos(p.planear(CONVERSION))),2)
        for ejemplo in ("suma(f()) = 7","suma(4) = int(5)","suma(3) = 10 ** 3","suma(objeto) = 2"):
            self.assertFalse(tareas.ejemplos(p.planear("Proyecto desde cero en Python para sumar. "+ejemplo)))
        self.assertFalse(tareas.ejemplos(p.planear(CONVERSION,version=3)))

    def test_contradiccion(self):
        self.assertIn("4000",self.x.decir(CONVERSION.replace("4000","400")))
        self.assertEqual(self.x.estado["stage"],"paused")
        self.assertFalse(p.BASE.exists())
        self.assertIn("dos resultados",self.x.decir(CONVERSION+"; centimetros(3) = 999"))
        self.x.aprobar.assert_not_called()
        self.assertFalse(tareas.contradiccion(p.planear(CONVERSION)))

    def test_cambio_de_modelo_al_reanudar(self):
        self.x.decir(CONVERSION)
        def pausar(k,x="",**kw):
            self.enviar(k,x,**kw)
            if k=="progress" and kw["value"]==1 and x.startswith("Verificado"):self.x.stop.set()
        with patch.object(p,"preguntar",return_value=ESCALA):
            p.construir(p.planear(CONVERSION),"",pausar,self.x.stop)
        ident=self.estado["ref"]
        previo=self.archivos(ident)
        self.x.stop.clear()
        perfiles.iniciar(perfiles.Config(modelo="segundo"))
        self.x.estado={"ref":ident}
        self.x.aprobar.return_value=False
        with patch.object(p,"preguntar",return_value=CONSOLA) as ia:
            self.x.decir("Reanudar proyecto "+ident)
            self.assertEqual(self.archivos(ident),previo)
            ia.assert_not_called()
            self.x.aprobar.return_value=True
            self.x.decir("Reanudar proyecto "+ident)
            self.assertEqual(ia.call_count,1)
            self.assertIn("centimetros",ia.call_args.args[1])
        self.assertEqual(len(p.inspeccion(ident)[1]),5)
        self.assertEqual(self.x.aprobar.call_count,2)
        self.assertTrue(previo.items()<=self.archivos(ident).items())

    def test_ignorar_ediciones_ajenas(self):
        enviado=ESCALA.replace("1000","12")
        recibido=ESCALA.replace("100\n","99\n")+"\ndef otra():return 0"
        self.assertEqual(tareas.sustituir(enviado,recibido,"milimetros"),ESCALA)
        with self.assertRaises(p.Aviso):tareas.sustituir(enviado,"def milimetros(m):return m","milimetros")

    def test_interrupcion_entre_dos_reparaciones(self):
        ident=self.escala(ESCALA.replace(" * 1000"," * 5").replace(" * 100"," * 2"))
        copia=self.archivos(ident)
        def avance(k,texto="",**kw):
            self.enviar(k,texto,**kw)
            if k=="status" and texto.startswith("Comprobada"):self.x.stop.set()
        with patch.object(p,"preguntar",return_value=ESCALA) as ia:
            p.laboratorio_proyecto(ident,avance,self.x.stop)
            self.assertEqual(ia.call_count,1)
        self.assertEqual(copia,self.archivos(ident))
        self.assertTrue(list((p.BASE.parent/"avances").glob("*.json")))
        self.x.stop.clear()
        perfiles.iniciar(perfiles.Config(modelo="otro"))
        self.x.aprobar.return_value=False
        with patch.object(laboratorio,"probar") as ejecutar:
            self.assertIn("Cancelé",self.prueba(ident))
            ejecutar.assert_not_called()
        self.x.aprobar.return_value=True
        with patch.object(p,"preguntar",return_value=ESCALA.replace(" * 100\n"," * 20\n")) as ia:
            self.assertIn("Pasaron",self.prueba(ident))
            self.assertEqual(ia.call_count,1)
            self.assertIn("exclusivamente la función milimetros",ia.call_args.args[0])
        self.assertEqual(copia,self.archivos(ident))
        self.assertEqual(self.leer(self.x.estado["ref"])["logica.py"],ESCALA)
        self.assertFalse(list((p.BASE.parent/"avances").glob("*.json")))

    def test_tres_fallos_en_cadena(self):
        plan=p.planear(REGISTRO)
        src={"logica.py":LOGICA,"datos.py":DATOS}
        src["consultas.py"]=modulos.construir_consulta(plan,src).replace("min(valores)","max(valores)")
        src["principal.py"]=modulos.enlazar(plan,src).replace("elif opcion == '5':","elif opcion == '9':")
        src["pruebas.py"]=PRUEBAS
        ident=self.crear(plan,src)
        previo=self.archivos(ident)
        perfiles.iniciar(perfiles.Config(modelo="segundo"))
        with patch.object(p,"preguntar",side_effect=AssertionError("No regenerar otras funciones")):
            respuesta=self.prueba(ident)
        self.assertIn("Pasaron",respuesta)
        nuevo=self.leer(self.x.estado["ref"])
        self.assertEqual(previo,self.archivos(ident))
        self.assertEqual({n for n in src if src[n]!=nuevo[n]},{"datos.py","consultas.py","principal.py"})
        def cuerpos(txt):
            return {f.name:ast.get_source_segment(txt,f) for f in modulos.funciones(ast.parse(txt)).values()}
        a,b=[cuerpos(x["consultas.py"]) for x in (src,nuevo)]
        self.assertEqual([n for n in a if a[n]!=b[n]],["minimo_minutos_por_turno"])
        self.assertIn("primer uso",motor.aprendido("Python datos.py"))
        self.assertIn("resumen",motor.aprendido("Python consultas.py"))
        self.assertEqual(motor.aprendido("Python logica.py"),"")

    def test_no_perder_casos(self):
        antes={"casos":{"a":"ok","b":"fallo"},"total":2}
        for estados in ({"b":"ok"},{"c":"ok","b":"ok"},{"a":"error","b":"ok"}):
            with self.assertRaises(p.Aviso):
                tareas.validar_progreso(antes,dict(casos=estados,total=len(estados),limite=False,detalle=""),"logica")

    def test_error_sin_culpar_otro_modulo(self):
        ident=self.escala(ESCALA.replace("* 1000","* 8"))
        with patch.object(p,"preguntar",return_value="def centimetros(metros):return 100"):
            with self.assertRaisesRegex(p.Aviso,"Conservé el original"):
                self.prueba(ident)
        self.assertEqual(len(list(p.BASE.iterdir())),1)
        self.assertFalse(motor.aprendido("Python logica.py"))

