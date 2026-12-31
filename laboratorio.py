"""Pruebas Python en un proceso WebAssembly con memoria y tiempo limitados."""
from pathlib import Path
import ast
import json
import subprocess
import sys
import threading
import time

LAB=Path(__file__).resolve().parent/"dependencias"/"lab"
MODULOS=("logica.py","datos.py","consultas.py","principal.py","pruebas.py")

# Caso de integración del controlador. Se agrega solo a la copia en memoria.
# Es independiente de los nombres de clientes, importes o datos del proyecto.
PRIMER_USO='''
import unittest as _ut_lumbre
class _LumbrePrimerUso(_ut_lumbre.TestCase):
    def test_primera_lectura(self):
        import datos
        from unittest.mock import patch
        def ausente(*args,**kwargs):
            raise FileNotFoundError("archivo virtual ausente")
        with patch("builtins.open",ausente),patch("io.open",ausente):
            self.assertEqual(datos.leer("archivo_virtual"),[])
'''

def contrato_enteros(plan,src):
    """Solo si todos los argumentos de la única operación tienen límites explícitos."""
    from modulos import funciones,enteros_desde_cero,enteros_positivos,simple
    import re
    t=simple(plan.pedido)
    if not re.search(r"\b(?:lanza|lanzar|con|usar|usa|arroja|genera) valueerror\b",t):return
    if re.search(r"\b(?:no|sin|evita) (?:lanz\w*|usar?|arrojar?|generar?|valueerror)\b",t):return
    cero=enteros_desde_cero(t)
    positivos=enteros_positivos(t)
    if not cero|positivos or cero&positivos:return
    fs=funciones(ast.parse(src))
    if len(fs)!=1:return
    f=next(iter(fs.values()))
    a=f.args
    if f.decorator_list or a.defaults or a.posonlyargs or a.kwonlyargs or a.vararg or a.kwarg:return
    if not 1<=len(a.args)<=8 or {p.arg for p in a.args}!=cero|positivos:return
    return f,{p.arg:int(p.arg in positivos) for p in a.args}

def reparar_enteros(plan,src):
    contrato=contrato_enteros(plan,src)
    if not contrato:return
    f,limites=contrato
    resto=f.body[int(ast.get_docstring(f) is not None):]
    if not resto or resto[0].lineno<=f.lineno:return
    lineas=src.splitlines(keepends=True)
    pos=resto[0].lineno-1
    margen=lineas[pos][:resto[0].col_offset]
    if not margen.isspace() or "\t" in margen:return
    if any(isinstance(n,ast.Name) and n.id in ("type","int","ValueError") and isinstance(n.ctx,ast.Store) for n in ast.walk(f)):return
    controles=[]
    for nombre,minimo in limites.items():
        controles.extend([f"{margen}if type({nombre}) is not int or {nombre} < {minimo}:\n",
                          f"{margen}    raise ValueError('{nombre} debe ser un entero mayor o igual a {minimo}')\n"])
    lineas[pos:pos]=controles
    return "".join(lineas)

def con_controles(plan,fuentes):
    contrato=contrato_enteros(plan,fuentes["logica.py"])
    if contrato:
        f,limites=contrato
        if "_LumbreEnteros" in fuentes["pruebas.py"]:
            from local import Aviso
            raise Aviso("El proyecto ya usa el nombre reservado de la prueba de enteros.")
        # Solo se incorporan literales y nombres validados por el árbol sintáctico.
        prueba=f'''
import unittest as _ut_lumbre
class _LumbreEnteros(_ut_lumbre.TestCase):
    def test_limites(self):
        import logica
        limites = {limites!r}
        for campo, minimo in limites.items():
            for valor in (1.5, minimo - 1):
                args = dict.fromkeys(limites, 1)
                args[campo] = valor
                with self.assertRaises(ValueError, msg=campo):
                    getattr(logica, {f.name!r})(**args)
'''
        fuentes=fuentes|{"pruebas.py":fuentes["pruebas.py"]+"\n"+prueba}
    if "datos.py" not in fuentes or not any(k in dict(plan.archivos)["datos.py"] for k in ("JSON","CSV")):
        return fuentes
    from modulos import funciones,firma
    fs=funciones(ast.parse(fuentes["datos.py"]))
    if not {"leer","guardar"}<=set(fs):return fuentes
    try:firma(fs["leer"]).bind(None)
    except TypeError:return fuentes
    if "_LumbrePrimerUso" in fuentes["pruebas.py"]:
        from local import Aviso
        raise Aviso("El proyecto reservó un nombre del laboratorio. No pude añadir la comprobación.")
    return fuentes|{"pruebas.py":fuentes["pruebas.py"]+"\n"+PRIMER_USO}

def reparar_inicio(src):
    """Solo envolver la lectura simple que dejó escapar FileNotFoundError."""
    arbol=ast.parse(src)
    from modulos import funciones
    f=funciones(arbol).get("leer")
    if f is None or f.decorator_list or any(isinstance(n,(ast.Try,ast.TryStar,ast.Yield,ast.YieldFrom)) for n in ast.walk(f)):return None
    if not any(isinstance(n,ast.Call) and getattr(n.func,"id",getattr(n.func,"attr","")) in ("open","read_text") for n in ast.walk(f)):return None
    doc=int(ast.get_docstring(f) is not None)
    resto=f.body[doc:]
    if not resto:return None
    # Conservar comentarios y el resto del módulo tal como estaban.
    if resto[0].lineno<=f.lineno or any(isinstance(n,ast.Constant) and n.lineno!=n.end_lineno for n in ast.walk(f)):return None
    lineas=src.splitlines(keepends=True)
    a=resto[0].lineno-1
    b=f.end_lineno
    margen=lineas[a][:resto[0].col_offset]
    if not margen.isspace() or "\t" in margen:return None
    cuerpo="".join("    "+q for q in lineas[a:b]).rstrip("\r\n")
    return "".join(lineas[:a])+margen+"try:\n"+cuerpo+"\n"+margen+"except FileNotFoundError:\n"+margen+"    return []\n"+"".join(lineas[b:])
# Este texto es el programa de arranque del intérprete invitado. El proceso
# anfitrión nunca importa las fuentes ni las escribe en un directorio ejecutable.
INVITADO=r'''
import sys,json,unittest,traceback,types,io,contextlib
archivos=json.loads(sys.argv[1])
sys.argv=["pruebas.py"]
def cargar(nombre):
    modulo=types.ModuleType(nombre)
    modulo.__file__=nombre+".py"
    sys.modules[nombre]=modulo
    exec(compile(archivos[modulo.__file__],modulo.__file__,"exec"),modulo.__dict__)
    return modulo
salida=sys.stdout
registro=io.StringIO()
estado={"ok":False,"total":0,"detalle":"Sin pruebas válidas"}
try:
    with contextlib.redirect_stdout(registro), contextlib.redirect_stderr(registro):
        for nombre in ("logica","datos","consultas","principal"):
            if nombre+".py" in archivos:cargar(nombre)
        suite=unittest.defaultTestLoader.loadTestsFromModule(cargar("pruebas"))
        def enumerar(grupo):
            for caso in grupo:
                if isinstance(caso,unittest.TestSuite):yield from enumerar(caso)
                else:yield caso
        casos=list(enumerar(suite))
        def clave(caso):return unittest.TestCase.id(getattr(caso,"test_case",caso))
        estados={clave(c):"ok" for c in casos}
        if len(estados)!=len(casos) or len(casos)>64:raise ValueError("Pruebas duplicadas o más de 64 casos")
        res=unittest.TextTestRunner(stream=registro,verbosity=1).run(suite)
        for lista,etiqueta in ((res.failures,"fallo"),(res.errors,"error"),(res.skipped,"omitido"),(res.expectedFailures,"omitido")):
            for caso,detalle in lista:
                if "_LumbrePrimerUso.test_" in clave(caso) and "FileNotFoundError: archivo virtual ausente" in detalle:
                    etiqueta_caso="ausente"
                elif "_LumbreEnteros.test_" in clave(caso) and "ValueError not raised" in detalle:
                    etiqueta_caso="entero"
                else:etiqueta_caso=etiqueta
                estados[clave(caso)]=etiqueta_caso
        for caso in res.unexpectedSuccesses:estados[clave(caso)]="omitido"
        estado["casos"]=estados
        estado["total"]=res.testsRun
        estado["ok"]=res.testsRun>0 and res.wasSuccessful() and not res.skipped and not res.expectedFailures and res.testsRun==len(estados)
        estado["detalle"]=registro.getvalue()[-1500:]
except BaseException:
    estado["detalle"]=traceback.format_exc()[-1400:]
salida.write(json.dumps(estado,ensure_ascii=True))
salida.flush()
'''

def huesped():
    sys.path.insert(0,str(LAB))
    import wasmtime as w
    configuracion=w.Config()
    configuracion.consume_fuel=True
    configuracion.cranelift_opt_level="none"
    motor=w.Engine(configuracion)
    modulo=w.Module.from_file(motor,str(LAB/"python.wasm"))
    salida=bytearray()
    def recibir(b):
        if len(salida)<32768:salida.extend(b[:32768-len(salida)])
        return len(b)
    with w.Store(motor) as store:
        store.set_limits(memory_size=128*1024*1024,instances=1)
        store.set_fuel(12_000_000_000)
        wasi=w.WasiConfig()
        wasi.argv=["python","-B","-S","-c",INVITADO,sys.stdin.buffer.read(400000).decode("ascii")]
        wasi.env=[("PYTHONHOME","/runtime"),("PYTHONUTF8","1")]
        wasi.preopen_dir(str(LAB/"lib"),"/runtime/lib",False)
        wasi.stdout_custom=recibir
        wasi.stderr_custom=lambda b:len(b)
        store.set_wasi(wasi)
        enlace=w.Linker(motor)
        enlace.define_wasi()
        try:
            instancia=enlace.instantiate(store,modulo)
            instancia.exports(store)["_start"](store)
        except (w.Trap,w.WasmtimeError):
            return dict(ok=False,total=0,detalle="El entorno aislado interrumpió el programa por un límite o error de ejecución.",limite=True)
    return json.loads(salida)

def probar(fuentes,stop,segundos=14):
    from local import Aviso
    if "pruebas.py" not in fuentes or not fuentes.keys()<=set(MODULOS):
        raise Aviso("Necesito un proyecto Python con pruebas.py para hacer la comprobación aislada.")
    datos=json.dumps(fuentes,ensure_ascii=True).encode("ascii")
    if len(datos)>370000:raise Aviso("El proyecto supera el tamaño de la sesión aislada.")
    if stop.is_set():raise Aviso("Prueba cancelada.")
    if not (LAB/"python.wasm").is_file():raise Aviso("Falta Python para WebAssembly. No ejecuté el proyecto.")
    proceso=subprocess.Popen([sys.executable,"-I","-B","-X","utf8",str(Path(__file__).resolve()),"--wasi"],
        stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,cwd=LAB,
        creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    fin=time.monotonic()+segundos
    enviado=False
    try:
        while True:
            if stop.is_set():raise Aviso("Prueba cancelada.")
            if time.monotonic()>=fin:raise Aviso("Se agotó el tiempo de la prueba aislada.")
            try:
                out,_=proceso.communicate(None if enviado else datos,timeout=.15)
                break
            except subprocess.TimeoutExpired:enviado=True
        try:
            r=json.loads(out)
            if (proceso.returncode!=0 or type(r)!=dict or type(r.get("total"))!=int or
                type(r.get("ok"))!=bool or type(r.get("detalle"))!=str or not 0<=r["total"]<=100000
                or (r["ok"] and not r["total"])):raise ValueError()
            r["detalle"]=r["detalle"][-1500:]
            casos=r.get("casos",{})
            if (not isinstance(casos,dict) or len(casos)!=r["total"] or len(casos)>64 or
                    any(len(k)>260 or v not in ("ok","fallo","error","omitido","ausente","entero") for k,v in casos.items())
                    or (casos and all(v=="ok" for v in casos.values())!=r["ok"])):raise ValueError()
            return {k:r[k] for k in ("total","ok","detalle")}|{"limite":r.get("limite") is True,"casos":casos}
        except (ValueError,KeyError,RecursionError):
            raise Aviso("El laboratorio no devolvió un resultado válido. No ejecuté nada en Windows fuera del intérprete aislado.")
    finally:
        if proceso.poll() is None:proceso.kill()
        proceso.wait()
        for pipe in (proceso.stdin,proceso.stdout):pipe.close()

if __name__=="__main__" and sys.argv[1:]==["--wasi"]:
    print(json.dumps(huesped(),ensure_ascii=True),flush=True)

