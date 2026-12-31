"""Ensayo manual con el modelo local activo y proyectos temporales en WASI."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import json, tempfile, threading, time, re, hashlib
from unittest.mock import patch
import lumbre, local, motor, perfiles, laboratorio, proyectos as p

BASE=Path(__file__).resolve().parent/"ensayos"/"transferencia"
CASOS={
 "reparto":("Quiero algo en Python para mis rutas de reparto.",
    "Desde cero, registrar recorridos con ruta, unidad y minutos. Guardar en CSV y calcular el máximo de minutos por ruta. Minutos enteros positivos. Rechaza valores inválidos con ValueError. Incluye pruebas."),
 "taller":("Quiero algo para mi taller, en Python, desde cero.",
    "Calcular el coste de un pedido. La función coste(unidades, precio, descuento) devuelve el total con descuento porcentual, sin redondear. Unidades enteras positivas, precio mayor o igual a cero, descuento de 0 a 100 incluidos. Lanza ValueError si algo es inválido. Incluye pruebas."),
 "sensores":("Hazme algo en Python para mis sensores.",
    "Desde cero, registrar lecturas de temperatura por sensor, guardar en JSON y calcular el promedio por sensor. Temperaturas en grados, admite el cero y negativos. Rechaza un sensor vacío con ValueError. Incluye pruebas."),
 "pedidos":("Un proyecto en Python desde cero para mis pedidos.",
    "Registrar pedidos con cliente, producto y cantidad. Guardar en CSV y calcular la suma de cantidad por cliente. Cantidad entera positiva. Rechaza cantidades inválidas con ValueError. Incluye pruebas."),
 "cajas":("Necesito un proyecto para mi negocio, como el otro.",
    "En Python desde cero, calcular cuántas cajas se requieren para enviar piezas. Define cajas(piezas, capacidad) que devuelve un entero, redondeando hacia arriba. Piezas enteras desde cero, capacidad entera positiva. Para datos inválidos lanza ValueError. Incluye pruebas.")
}
TESTS={
"reparto":'''import unittest,logica,consultas
class Independientes(unittest.TestCase):
    def test_duracion(self):
        for v in (0,-1,2.5):
            with self.subTest(v=v),self.assertRaises(ValueError):logica.crear_registro("A","Unidad 2",v)
    def test_maximo(self):
        filas=[logica.crear_registro(k,"U",t) for k,t in [("A",9),("A",100),("B",21),("A",3)]]
        self.assertEqual(consultas.consultar(filas),{"A":100,"B":21})
        self.assertEqual(consultas.consultar([dict(f,minutos=str(f["minutos"])) for f in filas]),{"A":100,"B":21})
        self.assertEqual(consultas.consultar([]),{})
''',
"taller":'''import unittest,logica
class Independientes(unittest.TestCase):
    def test_coste(self):
        self.assertAlmostEqual(logica.coste(3,12.50,10),33.75)
        self.assertEqual(logica.coste(2,23,100),0)
        self.assertEqual(logica.coste(1,0,0),0)
    def test_invalidos(self):
        for args in [(0,5,1),(2.5,3,5),(3,-1,4),(1,10,-1),(1,100,101)]:
            with self.subTest(args=args), self.assertRaises(ValueError):logica.coste(*args)
''',
"cajas":'''import unittest,logica
class Independientes(unittest.TestCase):
    def test_cajas(self):
        for args,n in [((0,7),0),((1,8),1),((15,4),4),((20,4),5)]:
            r=logica.cajas(*args)
            self.assertIs(type(r),int)
            self.assertEqual(r,n)
    def test_invalidos(self):
        for args in [(1,0),(-1,1),(1.5,2),(9,1.5),(3,-1)]:
            with self.subTest(args=args),self.assertRaises(ValueError):logica.cajas(*args)
''',
"sensores":'''import unittest,logica,consultas
class Independientes(unittest.TestCase):
    def test_registros(self):
        r=logica.crear_registro(sensor="A",temperatura=-2)
        self.assertEqual(r["sensor"],"A")
        self.assertEqual(float(r["temperatura"]),-2)
        self.assertEqual(float(logica.crear_registro(sensor="B",temperatura=0)["temperatura"]),0)
        with self.assertRaises(ValueError):logica.crear_registro(sensor="",temperatura=2)
    def test_agregacion(self):
        self.assertEqual(consultas.consultar([]),{})
        registros=[logica.crear_registro(sensor=k,temperatura=v) for k,v in [("A",-5),("B",0),("A",3)]]
        self.assertEqual(consultas.consultar(registros),{"A":-1,"B":0})
''',
"pedidos":'''import unittest,logica,consultas
class Independientes(unittest.TestCase):
    def test_cantidad(self):
        for valor in (0,-2,1.5):
            with self.subTest(valor=valor),self.assertRaises(ValueError):logica.crear_registro(cliente="A",producto="P",cantidad=valor)
    def test_total(self):
        registros=[logica.crear_registro(cliente=k,producto="P",cantidad=v) for k,v in [("A",2),("B",4),("A",3)]]
        self.assertEqual(consultas.consultar(registros),{"A":5,"B":4})
        self.assertEqual(consultas.consultar([]),{})
'''
}

def sha(s):return hashlib.sha256(s.encode()).hexdigest()

def ejecutar(modelo,caso,ronda,memoria):
    assert caso in CASOS and re.fullmatch("[a-z0-9_-]+",ronda) and re.fullmatch("[a-z0-9_-]+",memoria)
    BASE.mkdir(exist_ok=True)
    assert not BASE.is_symlink() and not BASE.is_junction()
    alias=perfiles.alias(modelo)
    actual=perfiles.inventario("ps")
    if len(actual)!=1 or actual[0].get("identifier")!=alias or actual[0].get("modelKey")!=modelo or actual[0].get("status")!="idle" or actual[0].get("queued"):
        raise SystemExit("Se necesita el modelo de ensayo activo y sin otras tareas.")
    db=BASE/(memoria+".sqlite3")
    registro=BASE/(ronda+"-"+caso+".json")
    if registro.exists():raise SystemExit("Elige otro identificador de ronda.")
    log={"modelo":modelo,"alias":alias,"caso":caso,"memoria":memoria,"inicio":time.time(),"pedidos":list(CASOS[caso]),"etapas":[],"eventos":[],"llamadas":[]}
    def guardar():registro.write_text(json.dumps(log,indent=2,ensure_ascii=False),"utf8")
    cliente=local.httpx.Client.send
    def medir(self,request,*args,**kw):
        if request.url.host!="127.0.0.1":raise RuntimeError("Solo se permite la prueba local.")
        if request.method=="POST":
            j=json.loads(request.content)
            assert j["model"]==alias
            instrucciones=j["messages"][0]["content"]
            item={"id":j["model"],"recibidas":[k for k,v in motor.AYUDAS.items() if v in instrucciones],
                  "system":sha(instrucciones),"entrada":sha(j["messages"][-1]["content"])}
            log["llamadas"].append(item)
            guardar()
            resp=cliente(self,request,*args,**kw)
            item["http"]=resp.status_code
            item["fin"]=resp.json()["choices"][0].get("finish_reason")
            item["tokens"]=resp.json().get("usage",{}).get("completion_tokens")
            item["salida"]=resp.json()["choices"][0]["message"]["content"][:4200]
            return resp
        return cliente(self,request,*args,**kw)
    estado={}
    def enviar(k,x="",**kw):
        if k=="project":estado.update(kw)
        if k in ("status","result","error"):
            log["eventos"].append(x[:550])
            print(k,x[:170],flush=True)
            guardar()
    def conceder(texto,ruta,nivel,detalle=""):
        assert ruta=="project" and texto in ("Crear archivos","Probar y corregir")
        return True
    def pedir(t):
        motor.activar(db)
        perfiles.iniciar(perfiles.Config(modelo=modelo,contexto_tokens=8192,respuesta_tokens=1300))
        lumbre.run(dict(mode="projects",permission="ask",text=t,project=estado.get("ref","")))
        log["etapas"].append(estado.get("stage"))
        guardar()
    with tempfile.TemporaryDirectory(prefix="Lumbre-ensayo-") as d,patch.object(p,"BASE",Path(d)/"proyectos"),\
        patch.object(p,"PLANTILLAS",None),patch.object(lumbre,"send",enviar),patch.object(lumbre,"permiso",conceder),\
        patch.object(local.httpx.Client,"send",medir):
        try:
            inicial,detalle=CASOS[caso]
            pedir(inicial)
            if estado.get("stage")!="clarify" or p.BASE.exists():return
            pedir(detalle)
            if estado.get("stage")!="plan" or p.BASE.exists():return
            plan=p.planear(p.restaurar(estado["ref"],"ask","projects")[1])
            assert plan.tipo=="modular" and not plan.solo and "pruebas.py" in dict(plan.archivos)
            log["plan"]=[n for n,_ in plan.archivos]
            pedir("Crear archivos")
            if not estado.get("lab"):return
            ident=estado["ref"]
            antes={}
            p.inspeccion(ident,antes)
            log["original"]={k:sha(v) for k,v in antes.items()}
            pedir("Probar y corregir")
            log["laboratorio"]=log["eventos"][-1].startswith("Pasaron ")
            log["revision"]=estado["ref"]!=ident
            nuevos={}
            p.inspeccion(ident,nuevos)
            assert antes==nuevos
            src={}
            p.inspeccion(estado["ref"],src)
            assert src["pruebas.py"]==antes["pruebas.py"]
            log["archivos"]={k:sha(v) for k,v in src.items()}
            unit=pruebas_independientes(caso)
            log["independiente"]=laboratorio.probar(src|{"pruebas.py":unit},threading.Event())
            print("independiente",log["independiente"],flush=True)
            if not log["laboratorio"] or not log["independiente"]["ok"]:
                print(src["logica.py"][:1300],src["pruebas.py"][:1100],flush=True)
        finally:
            log["experiencia"]=motor.bd("SELECT * FROM experiencia ORDER BY tarea,evento")
            log["segundos"]=round(time.time()-log["inicio"],1)
            guardar()
            print(log["etapas"],log["experiencia"],log["segundos"],flush=True)

MUESTRAS={"pedidos":[dict(cliente="A",producto="caña, azul",cantidad=2),dict(cliente="B",producto="pieza",cantidad=6)],
          "reparto":[dict(ruta='Norte, "A"',unidad="Camión 1",minutos=9),dict(ruta='Norte, "A"',unidad="Camión 2",minutos=100)],
          "sensores":[dict(sensor="A1",temperatura=-2.0),dict(sensor="A1",temperatura=7.0)]}
ESPERADOS={"pedidos":{"A":2,"B":6},"sensores":{"A1":2.5},"reparto":{'Norte, "A"':100}}

def pruebas_independientes(caso):
    unit=TESTS[caso]
    if caso in MUESTRAS:
        unit+=PRUEBA_DATOS.replace("MUESTRA",repr(MUESTRAS[caso])).replace("ESPERADO",repr(ESPERADOS[caso]))
    return unit

PRUEBA_DATOS='''
class Vuelta(unittest.TestCase):
    def test_guardar_leer(self):
        import io,datos
        from unittest.mock import patch
        contenido=[]
        class Archivo(io.StringIO):
            def __exit__(self,*args):contenido.append(self.getvalue())
        def abrir(ruta,mode="r",*args,**kw):
            if "r" in mode and not contenido:raise FileNotFoundError
            return Archivo(contenido[-1] if "r" in mode else "")
        filas=MUESTRA
        with patch("builtins.open",abrir),patch("io.open",abrir):
            self.assertEqual(datos.leer("prueba"),[])
            datos.guardar("prueba",[])
            self.assertEqual(datos.leer("prueba"),[])
            datos.guardar("prueba",filas)
            leidas=datos.leer("prueba")
        self.assertEqual(len(leidas),len(filas))
        for anterior,nueva in zip(filas,leidas):
            self.assertEqual(set(anterior),set(nueva))
            for clave,v in anterior.items():
                if isinstance(v,str):self.assertEqual(v,nueva[clave])
                else:self.assertEqual(v,float(nueva[clave]))
    def test_menu(self):
        import io,principal
        from unittest.mock import patch
        contenido=[]
        class Archivo(io.StringIO):
            def __exit__(self,*args):
                if self.escribir:contenido.append(self.getvalue())
        def abrir(ruta,mode="r",*args,**kw):
            if "r" in mode and not contenido:raise FileNotFoundError
            archivo=Archivo(contenido[-1] if "r" in mode else "")
            archivo.escribir="w" in mode
            return archivo
        entradas=[]
        for fila in MUESTRA:
            entradas.extend(["1",*map(str,fila.values())])
        entradas.extend(["2","0"])
        with patch("builtins.open",abrir),patch("io.open",abrir),patch("builtins.input",side_effect=entradas) as pedir,patch("builtins.print") as ver:
            principal.main()
        self.assertEqual(len(contenido),2)
        self.assertEqual(pedir.call_count,len(entradas))
        ver.assert_called_with(ESPERADO)
'''

if __name__=="__main__":
    claves={x["paramsString"][0]:x["modelKey"] for x in perfiles.inventario() if x.get("paramsString") in ("4B","7B","8B") and "qwen" in x["modelKey"] and x["modelKey"]!="qwen3-8b"}
    modelo,ronda,memoria,*casos=sys.argv[1:]
    for caso in casos:ejecutar(claves[modelo],caso,ronda,memoria)

