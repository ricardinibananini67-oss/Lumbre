"""Prueba manual con dos modelos locales, archivos sintéticos y laboratorio WASI."""
import sys, os, json, threading, tempfile, time, subprocess, ast
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import lumbre, proyectos as p, tareas, modulos, motor, perfiles as pf, local, laboratorio

RAIZ=Path(__file__).resolve().parent/"ensayos"/"tareas"
PEDIDOS={
    "conversion":("Necesito algo para mi taller en Python, desde cero.",
        "En Python desde cero, convertir longitudes con dos funciones independientes. Define centimetros(metros) que multiplica por cien y milimetros(metros) que multiplica por mil. Ejemplos; centimetros(3) = 300; milimetros(4) = 4000; incluye pruebas."),
    "entregas":("Quiero un proyecto en Python desde cero para mis rutas de reparto.",
        "Registrar entregas con zona, chofer y cajas. Guardar en CSV. Calcular la suma de cajas por zona, el máximo de cajas por chofer y el promedio de cajas por zona. Cajas enteras positivas. Para valores inválidos lanza ValueError. Incluye pruebas."),
    "parque":("Crea un proyecto en Python desde cero para mi taller.",
        "Registrar servicios con maquina, tecnico, turno y minutos. Guardar en JSON. Calcular la suma de minutos por tecnico, el mínimo de minutos por turno, el máximo de minutos por maquina y el promedio de minutos por tecnico. Minutos enteros positivos. Para datos inválidos lanza ValueError. Incluye pruebas.")
}

def modelo_inactivo():
    activos=pf.inventario("ps")
    if len(activos)!=1:raise RuntimeError("Se requiere una sola instancia local.")
    a=activos[0]
    if a.get("identifier")!=pf.alias(a["modelKey"]) or a["status"]!="idle" or a.get("queued")!=0 or a["contextLength"]!=8192:
        raise RuntimeError("La sesión no está libre o tiene otro contexto.")
    return a["modelKey"]


def cli(*args):
    subprocess.run([str(pf.LMS),*args],check=True,creationflags=subprocess.CREATE_NO_WINDOW,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,timeout=130)


def cargar(key):
    cli("load",key,"--context-length","8192","--parallel","1","--identifier",pf.alias(key),"-y")


def cambiar(key,permitidos):
    actual=modelo_inactivo()
    if actual not in permitidos:raise RuntimeError("Cambió la sesión activa.")
    if actual!=key:
        cli("unload",pf.alias(actual))
        cargar(key)
        assert modelo_inactivo()==key
    pf.iniciar(pf.Config(modelo=key,contexto_tokens=8192,respuesta_tokens=1400))


def guardar(ruta,x):
    ruta.write_text(json.dumps(x,indent=2,ensure_ascii=False),encoding="utf8")


def ensayo(raiz,nombre,primero,segundo):
    informe={"proyecto":nombre,"pedidos":PEDIDOS[nombre],"eventos":[],"permisos":[],"consultas":[]}
    archivo=raiz/(nombre+".json")
    estado={}
    stop=threading.Event()
    cliente=local.httpx.Client.send
    def medir(self,req,*a,**kw):
        if req.url.host!="127.0.0.1":raise RuntimeError("Solo se admite el servidor local.")
        if req.method!="POST":return cliente(self,req,*a,**kw)
        post=json.loads(req.content)
        assert post["model"]==pf.alias(pf.actual.modelo)
        resp=cliente(self,req,*a,**kw)
        informe["consultas"].append({"modelo":pf.actual.modelo,"respuesta":resp.json()["choices"][0]["message"]["content"][:4800]})
        guardar(archivo,informe)
        return resp
    def enviar(k,x="",**kw):
        if k=="project":estado.update(kw)
        if k in ("result","status"):
            informe["eventos"].append(x[:1000])
            print(nombre,x[:120],flush=True)
        if k=="progress" and kw["value"]==1 and x.startswith("Verificado") and not informe.get("corte") and nombre!="conversion":
            informe["corte"]=True
            stop.set()
        guardar(archivo,informe)
    def permitir(texto,ruta,nivel,detalle):
        assert ruta=="project" and (texto in ("Crear archivos","Probar y corregir") or texto=="Reanudar proyecto "+estado.get("ref",""))
        informe["permisos"].append([texto,pf.actual.modelo])
        return True
    def ejecutar(texto):
        lumbre.run(dict(mode="projects",permission="ask",text=texto,project=estado.get("ref","")))
    def claves(ident):
        return {r.name:[p.huella(r.read_bytes()),r.stat().st_mtime_ns] for r in p.carpeta(ident).iterdir() if r.is_file()}
    with tempfile.TemporaryDirectory(prefix="Lumbre-tareas-") as temp,patch.object(p,"BASE",Path(temp)/"proyectos"),\
         patch.object(p,"PLANTILLAS",None),patch.object(lumbre,"send",enviar),patch.object(lumbre,"permiso",permitir),\
         patch.object(lumbre,"stop",stop),patch.object(local.httpx.Client,"send",medir):
        try:
            motor.activar(Path(temp)/"ensayo.sqlite3")
            cambiar(primero,{primero,segundo})
            a,b=PEDIDOS[nombre]
            ejecutar(a)
            assert estado["stage"]=="clarify" and not p.BASE.exists(),estado
            ejecutar(b)
            assert estado["stage"]=="plan" and not p.BASE.exists(),estado
            ejecutar("Crear archivos")
            ident=estado["ref"]
            if informe.get("corte"):
                assert stop.is_set() and len(p.inspeccion(ident)[1])==1
                stop.clear()
                antes=claves(ident)
                cambiar(segundo,{primero,segundo})
                ejecutar("Reanudar proyecto "+ident)
                despues=claves(ident)
                assert all(despues[k]==v for k,v in antes.items())
                informe["conservado"]=sorted(antes)
            assert estado.get("lab"),"Proyecto incompleto"
            antes=claves(ident)
            ejecutar("Probar y corregir")
            assert claves(ident)==antes
            assert informe["eventos"][-1].startswith("Pasaron"),"La revisión no pasó"
            src={}
            plan=p.inspeccion(estado["ref"],src)[0]
            informe["plan"]=plan.mostrar()
            informe["modulos"]=src
            informe["independiente"]=laboratorio.probar(src|{"pruebas.py":independientes(nombre)},stop)
            assert informe["independiente"]["ok"],informe["independiente"]["detalle"][-350:]
            informe["ok"]=True
        except Exception as exc:
            informe["error"]=str(exc)[:500]
            print(nombre,"Fallo",informe["error"],flush=True)
        finally:guardar(archivo,informe)
    return informe.get("ok",False)


def independientes(nombre):
    if nombre=="conversion":
        return """import unittest,logica
class Escala(unittest.TestCase):
    def test_escalas(self):
        for v in (0,1,1.25,7,1.23456):
            self.assertAlmostEqual(logica.centimetros(v),v*100)
            self.assertAlmostEqual(logica.milimetros(v),v*1000)
"""
    if nombre=="entregas":
        filas=[["norte, río","A",4],["oeste","A",7],["norte, río","B",10]]
        esperado=[{"norte, río":14,"oeste":7},{"A":7,"B":10},{"norte, río":7,"oeste":7}]
    else:
        filas=[["M1","Ana","Día",9],["M1","José","Noche",40],["M2","Ana","Noche",7]]
        esperado=[{"Ana":16,"José":40},{"Día":9,"Noche":7},{"M1":40,"M2":7},{"Ana":8,"José":40}]
    return """import unittest,principal,io,logica
from unittest.mock import patch
class Consola(unittest.TestCase):
    def test_trabajo(self):
        entradas=[]
        for fila in FILAS:
            entradas.extend(["1",*map(str,fila)])
        salidas=ESPERADO
        entradas.extend([str(i+2) for i in range(len(salidas))]+["0"])
        archivos=[]
        class Archivo(io.StringIO):
            def __exit__(self,*a):
                if self.escribir:archivos.append(self.getvalue())
        def abrir(ruta,mode="r",*a,**kw):
            if not archivos and "r" in mode:raise FileNotFoundError
            f=Archivo(archivos[-1] if "r" in mode else "")
            f.escribir="w" in mode
            return f
        with patch("io.open",abrir),patch("builtins.open",abrir),patch("builtins.input",side_effect=entradas) as pedir,patch("builtins.print") as ver:
            principal.main()
        self.assertEqual(len(archivos),3)
        self.assertEqual(pedir.call_count,len(entradas))
        self.assertEqual([c.args[0] for c in ver.call_args_list if isinstance(c.args[0],dict)],salidas)
    def test_invalidos(self):
        for n in (-1,0,1.5):
            with self.assertRaises(ValueError):logica.crear_registro(*FILAS[0][:-1],n)
""".replace("FILAS",repr(filas)).replace("ESPERADO",repr(esperado))


if __name__=="__main__":
    original=modelo_inactivo()
    assert original.startswith("qwen3-8b-hivemind")
    segundo=next(k for k in pf.catalogo() if k.startswith("qwen2.5-coder-7b"))
    carpeta=RAIZ/time.strftime("%Y%m%d-%H%M%S")
    carpeta.mkdir(parents=True)
    print(carpeta,flush=True)
    try:
        resultados=[]
        for nombre in sys.argv[1:] or PEDIDOS:
            par=(segundo,original) if nombre=="parque" else (original,segundo)
            resultados.append(ensayo(carpeta,nombre,*par))
    finally:
        if not pf.inventario("ps"):cargar(original)
        cambiar(original,{original,segundo})
        print("Restaurado",modelo_inactivo(),flush=True)
    sys.exit(int(not all(resultados)))

