"""Contratos, aclaraciones, compatibilidad de proyectos y aprendizaje local."""
import ast
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch,Mock
import laboratorio
import lumbre
import local
import modulos as m
import motor
import perfiles
import proyectos as p
from ensayo_transferencia import CASOS
from pruebas_modulos import TEST, LOGICA, AGENDA, PIEZAS

class Transferencia(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(prefix="lumbre-transferencia-")
        self.addCleanup(temp.cleanup)
        self.raiz=Path(temp.name)
        self.db=self.raiz/"experiencia.sqlite3"
        self.enterContext(patch.object(p,"BASE",self.raiz/"proyectos"))
        self.enterContext(patch.object(p,"PLANTILLAS",None))
        self.enterContext(patch.object(perfiles,"actual",perfiles.Config()))
        self.enterContext(patch.object(perfiles,"usados",[]))
        self.enterContext(patch.object(perfiles,"origen",""))
        for nombre in ("ruta","gpu","contexto","ligero","aviso"):
            self.enterContext(patch.object(motor,nombre,None))
        motor.activar(self.db)
        self.estado={}
        self.stop=threading.Event()
        self.modelo=self.enterContext(patch.object(p,"modelo"))
        self.aprobar=Mock(return_value=False)

    def decir(self,t,modo="projects"):
        resultados=[]
        def enviar(k,x="",**kw):
            if k=="project":self.estado=kw
            if k=="result":resultados.append(x)
        self.assertTrue(p.gestionar(dict(mode=modo,permission="auto",project=self.estado.get("ref","")),
            t,"auto",enviar,self.aprobar,self.stop))
        return "".join(resultados)

    def test_ambiguedad(self):
        for a,b in CASOS.values():
            self.estado={}
            self.assertIn("¿",self.decir(a))
            self.assertEqual(self.estado["stage"],"clarify")
            self.decir(b)
            self.assertEqual(self.estado["stage"],"plan")
            texto=p.restaurar(self.estado["ref"],"auto","projects")[1]
            self.assertIn(b,texto)
            self.assertEqual(p.planear(texto).tipo,"modular")
            self.assertIn("pruebas.py",dict(p.planear(texto).archivos))
        self.modelo.assert_not_called()
        self.aprobar.assert_not_called()
        self.assertFalse(p.BASE.exists())

    def test_sin_bucle(self):
        for modo in ("projects","chat","reply"):
            for a in ("Haz un proyecto en Python para mis sensores","Un proyecto para mis pedidos, desde cero en Python",
                      "Hazme un proyecto de esos, tú sabes, en Python","Un proyecto para organizar mis cosas en Python, con pruebas"):
                self.estado={}
                self.assertIn("¿",self.decir(a,modo))
                self.assertNotIn("¿",self.decir("Tú sabrás",modo))
                self.assertEqual(self.estado["stage"],"paused")
                self.assertNotIn("¿",self.decir("Crear archivos",modo))
        self.aprobar.assert_not_called()
        self.assertFalse(p.BASE.exists())

    def test_ambito_sin_operacion(self):
        for t in ("Algo para mis rutas de reparto en Python", "Una aplicación para nuestra flota en Python",
                  "Hazme algo en Python para mi negocio de sombreros","Quiero algo en Python para mis clases de inglés"):
            self.estado={}
            self.assertIn("¿",self.decir(t))
            self.assertEqual(self.estado["stage"],"clarify")
            self.decir("Calcular la duración de cada recorrido en minutos")
            self.assertEqual(self.estado["stage"],"plan")
        self.estado={}
        self.decir("Un proyecto en Python para mi tienda que calcule impuestos")
        self.assertEqual(self.estado["stage"],"plan")
        self.aprobar.assert_not_called()

    def test_limites_y_peticiones_validas(self):
        for s in ("Convertir kilómetros a millas","registrar ventas por sucursal","sumar dos números","ordenar facturas por fecha",
                  "administrar tareas con fecha límite","filtrar clientes por ciudad","calcular el área de círculos"):
            self.estado={}
            self.decir("Un proyecto en Python desde cero para "+s)
            self.assertEqual(self.estado["stage"],"plan",s)
        self.decir("Crea un proyecto en Python para los sensores, solo el plan")
        self.decir("Registrar lecturas de presión por sensor en CSV. Incluye pruebas.")
        self.assertEqual(self.estado["stage"],"only")
        self.decir("Crear archivos")
        self.aprobar.assert_not_called()

    def test_version_dos(self):
        texto=" · ".join(CASOS["pedidos"])
        viejo=p.planear(texto,version=2)
        self.assertNotIn("consultas.py",dict(viejo.archivos))
        self.assertIn("consultas.py",dict(p.planear(texto).archivos))
        ident="fa112233aaff"
        ruta=p.carpeta(ident)
        ruta.mkdir(parents=True)
        ficha=p.ficha(viejo)
        self.assertEqual(ficha["version"],2)
        (ruta/".lumbre.json").write_bytes(p.codificar(ficha))
        self.assertEqual(p.inspeccion(ident)[0],viejo)

    def test_errores_nombres(self):
        roto='def test Caso correcto(self):\n    resultado Esperado = "resultado Esperado"\n    self.assertEqual(resultado Esperado,"x")\n'
        bien=m.unir_identificadores(roto)
        self.assertIn("def test_Caso_correcto(self)",bien)
        self.assertIn('resultado_Esperado = "resultado Esperado"',bien)
        ast.parse(bien)
        for texto in ("def foo():\n    pass\n","a_b=3\na b=2","def sumar dos(x): return x","a b = 4\nprint(c.d e)"):
            self.assertEqual(m.unir_identificadores(texto),texto)

    def test_codificacion_y_llamada(self):
        texto="""def guardar(ruta, registros):
    with open(ruta,'w',encoding='utf- utf-8') as f:
        json.dump registros, f, indent=2)
"""
        nuevo=m.reparar_codificacion(m.reparar_firma(texto))
        self.assertIn("json.dump(registros, f, indent=2)",nuevo)
        self.assertIn("encoding='utf-8'",nuevo)
        self.assertEqual(m.reparar_codificacion("x='utf- utf-8'"),"x='utf- utf-8'")
        roto="def f():\n    otra.ejecutar x, y)\n"
        self.assertEqual(m.reparar_firma(roto),roto)

    def test_contratos_generados(self):
        plan=p.planear(" · ".join(CASOS["pedidos"]))
        with self.assertRaises(local.Aviso):m.verificar_datos(plan,"def leer(f): return f.split(',')")
        with self.assertRaises(local.Aviso):m.verificar_entradas(plan.pedido,"def f(cantidad):\n    if cantidad < 0:raise ValueError()")
        with self.assertRaises(local.Aviso):m.verificar_entradas(" · ".join(CASOS["sensores"]),"def f(temperatura):return float(temperatura.strip())")
        with self.assertRaises(local.Aviso):m.revisar_casos(plan.pedido,
            "def test_x(self):\n    r=logica.crear_registro('x','y',1)\n    self.assertEqual(r,('x','y',1))",
            {"logica.py":"def crear_registro(a,b,c):return {'cliente':a,'producto':b,'cantidad':c}"})

    def test_csv_vacio(self):
        plan=p.planear(" · ".join(CASOS["pedidos"]))
        previos={"logica.py":"def crear_registro(a,b,c):return {'cliente':a,'producto':b,'cantidad':c}"}
        src="import csv\ndef guardar(f, filas):\n    claves=filas[0].keys()\n    csv.DictWriter(f,fieldnames=claves).writeheader()\n"
        nuevo=m.proteger_cabecera(plan,src,previos)
        self.assertIn("if filas else ('cliente', 'producto', 'cantidad')",nuevo)
        ast.parse(nuevo)
        self.assertEqual(m.proteger_cabecera(plan,nuevo,previos),nuevo)
        self.assertEqual(m.proteger_cabecera(plan,src,{}),src)
        otro=src.replace("fieldnames=claves","fieldnames=['columna']")
        self.assertEqual(m.proteger_cabecera(plan,otro,previos),otro)

    def test_transferir_sin_conceder(self):
        self.decir(CASOS["taller"][0]);self.decir(CASOS["taller"][1])
        plan=p.planear(" · ".join(CASOS["taller"]))
        actual=self.estado["ref"]
        raw="def coste(unidades, precio, descuento):\n    total neto = unidades * precio * (1-descuento/100)\n    return total neto"
        with patch.object(p,"preguntar",return_value=raw):
            src=p.generar(plan,"logica.py",Mock(),self.stop,{})
        self.assertIn("total_neto",src)
        motor.activar(self.db)
        perfiles.iniciar(perfiles.Config(modelo="modelo-siguiente"))
        self.assertEqual(p.restaurar(actual,"auto","projects"),("",""))
        self.decir("Crear archivos")
        self.aprobar.assert_not_called()
        with patch.object(p,"preguntar",return_value=src) as preguntar:
            p.generar(plan,"logica.py",Mock(),self.stop,{})
            sistema=preguntar.call_args.args[0]
            self.assertIn(motor.AYUDAS["nombres"],sistema)
            self.assertNotIn("total_neto",sistema)
        with patch.object(p,"preguntar",return_value=TEST) as preguntar:
            p.generar(plan,"pruebas.py",Mock(),self.stop,{"logica.py":LOGICA})
            self.assertNotIn(motor.AYUDAS["nombres"],preguntar.call_args.args[0])
        motor.activar(self.raiz/"vacia.sqlite3")
        self.assertFalse(motor.aprendido("Python logica.py"))

    def test_fallo_sin_premio(self):
        plan=p.planear(" · ".join(CASOS["taller"]))
        with patch.object(p,"preguntar",return_value="def coste( :"):
            with self.assertRaises(local.Aviso):p.generar(plan,"logica.py",Mock(),self.stop,{})
        self.assertFalse(motor.aprendido("Python logica.py"))
        self.assertFalse(p.BASE.exists())

    def test_vinculo(self):
        fuente="def doble(x):\n    return x + x\n\ndef main():\n    print(doble(5))\nif __name__ == '__main__':main()\n"
        previo={"logica.py":"def doble(x):return 2*x"}
        reparado=m.vincular_duplicado(fuente,previo)
        self.assertIn("from logica import doble",reparado)
        self.assertNotIn("def doble",reparado)
        m.revisar(p.planear("Proyecto desde cero en Python para duplicar números"),"principal.py",reparado,previo)
        for distinto in ("def doble(a,b):return a+b","def sumar(a):return a"):
            self.assertEqual(m.vincular_duplicado(fuente,{"logica.py":distinto}),fuente)

    def test_fallo_de_primera_lectura(self):
        plan=p.planear(AGENDA)
        fallido=PIEZAS[1].replace(" if Path(ruta).exists() else []","")
        evento={}
        def enviar(k,x="",**kw):
            if k=="project":evento["id"]=kw["ref"]
            if k=="result":evento["resultado"]=x
        with patch.object(p,"preguntar",side_effect=[LOGICA,fallido]+PIEZAS[2:]):
            p.construir(plan,"",enviar,self.stop)
        anterior=evento["id"]
        self.modelo.reset_mock()
        p.laboratorio_proyecto(anterior,enviar,self.stop)
        self.modelo.assert_not_called()
        self.assertNotEqual(anterior,evento["id"])
        self.assertIn("una de primer uso",evento["resultado"])
        self.assertIn("datos.py",evento["resultado"])
        self.assertIn("primer uso",motor.aprendido("Python datos.py"))
        self.assertFalse(motor.aprendido("Python logica.py"))
        original={};nueva={}
        p.inspeccion(anterior,original);p.inspeccion(evento["id"],nueva)
        self.assertEqual({n for n,s in original.items() if s!=nueva[n]},{"datos.py"})
        self.assertEqual(original["datos.py"],fallido)
        self.assertIn("except FileNotFoundError:",nueva["datos.py"])
        self.assertNotIn("_LumbrePrimerUso",nueva["pruebas.py"])

    def test_lectura_sin_reescritura(self):
        self.assertIsNone(laboratorio.reparar_inicio("def leer(p):return []"))
        self.assertIsNone(laboratorio.reparar_inicio("def leer(p):\n    try:return open(p).read()\n    except OSError:raise"))
        self.assertIsNone(laboratorio.reparar_inicio("def leer(p):return open(p).read()"))

    def test_limites_solo_si_se_piden(self):
        plan=p.planear(" · ".join(CASOS["cajas"]))
        src="def cajas(piezas, capacidad):\n    return -(-piezas // capacidad)\n"
        f,limites=laboratorio.contrato_enteros(plan,src)
        self.assertEqual(limites,{"piezas":0,"capacidad":1})
        for distinto in (src.replace("piezas","articulos"),src.replace("capacidad):","capacidad=2):"),
                         src+"\ndef precio(valor):return valor"):
            self.assertIsNone(laboratorio.contrato_enteros(plan,distinto))
        for otro in ("no lances ValueError","lanza TypeError","devuelve None"):
            modificado=p.planear(plan.pedido.replace("lanza ValueError",otro))
            self.assertIsNone(laboratorio.contrato_enteros(modificado,src))
        self.assertEqual(m.enteros_desde_cero("Días enteros no negativos, longitud entera mayor o igual a 0."),{"dias","longitud"})
        self.assertEqual(m.enteros_desde_cero("Un proyecto Python desde cero para mediciones"),set())

    def test_transferencia_de_limites(self):
        plan=p.planear("Crea un proyecto en Python desde cero para separar hojas en paquetes. Hojas enteras no negativas, tamaño entero positivo. Para entradas inválidas lanza ValueError. Incluye pruebas.")
        logica="def paquetes(hojas, tamano):\n    if tamano <= 0: raise ValueError()\n    return -(-hojas // tamano)\n"
        principal="import logica\ndef main():\n    print(logica.paquetes(int(input()),int(input())))\nif __name__=='__main__':main()\n"
        casos="import logica, unittest\nclass T(unittest.TestCase):\n    def test_ok(self):self.assertEqual(logica.paquetes(0,2),0)\n    def test_otro(self):self.assertEqual(logica.paquetes(8,3),3)\n"
        def enviar(k,x="",**kw):
            if k=="project":self.estado=kw
        with patch.object(p,"preguntar",side_effect=[logica,principal,casos]):
            p.construir(plan,"",enviar,self.stop)
        anterior=self.estado["ref"]
        with patch.object(p,"preguntar",side_effect=AssertionError("El contrato ya es explícito")):
            p.laboratorio_proyecto(anterior,enviar,self.stop)
        self.assertNotEqual(anterior,self.estado["ref"])
        original={};nuevo={}
        p.inspeccion(anterior,original);p.inspeccion(self.estado["ref"],nuevo)
        self.assertEqual(original["logica.py"],logica)
        self.assertEqual(nuevo["pruebas.py"],casos)
        self.assertEqual({n for n in original if original[n]!=nuevo[n]},{"logica.py"})
        perfiles.iniciar(perfiles.Config(modelo="segundo"))
        self.assertIn(motor.AYUDAS["enteros"],motor.aprendido("Python logica.py"))
        self.assertNotIn("hojas",motor.aprendido("Python logica.py"))
        self.assertFalse(motor.aprendido("Python datos.py"))

    def test_pruebas_sin_inventar_textos(self):
        fuente="def test_x(self):\n    self.assertIn('dato incorrecto',str(ctx.exception))"
        with self.assertRaises(local.Aviso):m.revisar_casos("comprueba errores",fuente)
        m.revisar_casos("Comprueba el mensaje exacto de error",fuente)
        m.revisar_casos("Comprueba errores","def test_y(self):\n    with self.assertRaises(ValueError): f()")

    def test_rechazar_interpretacion_de_datos(self):
        plan=p.planear(AGENDA)
        for op in ("exec","eval","compile","__import__"):
            with self.assertRaises(local.Aviso):m.revisar(plan,"datos.py","def leer(ruta):return "+op+"(ruta)",{})

    def test_mas_de_un_error(self):
        mal="import csv\ndef guardar(f, filas):\n    writer=csv.DictWriter(f, fieldnames=['x'])\n    writer.writerows filas\n"
        self.assertIn("writer.writerows(filas)",m.reparar_firma(mal))
        otro="def calcular(f):\n    f.writerows items\n"
        self.assertEqual(m.reparar_firma(otro),otro)

