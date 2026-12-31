"""Ensayo manual de recuperación con dos modelos locales y código sintético."""
import ast
import json
import sys
import tempfile
import threading
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent))

import ensayo_tareas as e
import proyectos as p
import perfiles as pf
import motor
import laboratorio
import tareas
import lumbre

PEDIDO = ("Crea un proyecto desde cero en Python para convertir metros. "
          "Define centimetros(metros) que multiplica por cien y milimetros(metros) que multiplica por mil. "
          "Ejemplos; centimetros(3) = 300; milimetros(4) = 4000; metros(2) = 2; incluye pruebas.")
LOGICA = """def centimetros(metros):
    return float(metros) * 7

def milimetros(metros):
    return float(metros) * 8

def metros(metros):
    return float(metros)
"""
PRINCIPAL = """import logica
def main():
    valor = float(input())
    print(logica.centimetros(valor), logica.milimetros(valor), logica.metros(valor))
if __name__ == '__main__':
    main()
"""


def ejecutar():
    original = e.modelo_inactivo()
    segundo = next(k for k in pf.catalogo() if k.startswith("qwen2.5-coder-7b"))
    assert original.startswith("qwen3-8b-hivemind")
    destino = e.RAIZ / "recuperacion.json"
    informe = {"modelos": [original, segundo], "eventos": [], "ok": False}
    estado = {}
    stop = threading.Event()
    with tempfile.TemporaryDirectory(prefix="Lumbre-recuperacion-") as d, \
         patch.object(p, "BASE", Path(d)/"proyectos"), patch.object(p, "PLANTILLAS", None):
        motor.activar(Path(d)/"memoria.sqlite3")
        def enviar(k, x="", **kw):
            if k=="project":estado.update(kw)
            if k in ("status", "result"):
                informe["eventos"].append(x)
                print(x[:150], flush=True)
        def permitir(texto, ruta, nivel, detalle):
            assert ruta=="project" and texto in ("Probar y corregir", "Crear archivos")
            return True
        try:
            e.cambiar(original, {original, segundo})
            plan=p.planear(PEDIDO)
            fuentes={"logica.py": LOGICA, "principal.py": PRINCIPAL,
                     "pruebas.py": tareas.pruebas_de_ejemplos(plan)}
            with patch.object(p, "generar", side_effect=lambda plan,n,*a:fuentes.get(n,"# Documento\n")), \
                 patch.object(p, "send", enviar, create=True):
                p.construir(plan,"",enviar,stop)
            ident=estado["ref"]
            def hashes(i):
                return {f.name:(p.huella(f.read_bytes()),f.stat().st_mtime_ns)
                        for f in p.carpeta(i).iterdir() if f.is_file()}
            antes=hashes(ident)
            def interrumpir(k,x="",**kw):
                enviar(k,x,**kw)
                if k=="status" and x.startswith("Comprobada ·"):stop.set()
            p.laboratorio_proyecto(ident,interrumpir,stop)
            assert stop.is_set() and hashes(ident)==antes
            cache=list((p.BASE.parent/"avances").glob("*.json"))
            assert len(cache)==1
            informe["avance_guardado"]=True
            stop.clear()
            e.cambiar(segundo,{original,segundo})
            llamadas=[]
            preguntar=p.preguntar
            def medir(*a,**kw):
                llamadas.append(pf.actual.modelo)
                return preguntar(*a,**kw)
            with patch.object(p,"preguntar",medir):
                p.laboratorio_proyecto(ident,enviar,stop)
            nuevo=estado["ref"]
            assert nuevo!=ident and hashes(ident)==antes
            assert not list((p.BASE.parent/"avances").glob("*.json"))
            src={}
            p.inspeccion(nuevo,src)
            anterior=ast.parse(LOGICA)
            posterior=ast.parse(src["logica.py"])
            def funciones(arbol):
                return {n.name:ast.dump(n) for n in arbol.body if isinstance(n,ast.FunctionDef)}
            a,b=funciones(anterior),funciones(posterior)
            cambiadas=[n for n in a if a[n]!=b[n]]
            assert cambiadas==["centimetros","milimetros"],cambiadas
            assert src["pruebas.py"]==fuentes["pruebas.py"]
            independiente=laboratorio.probar(src|{"pruebas.py":"""import unittest,logica
class T(unittest.TestCase):
    def test_decimales(self):
        for n in (0,1.2345,-2,50):
            self.assertAlmostEqual(logica.centimetros(n),n*100)
            self.assertAlmostEqual(logica.milimetros(n),n*1000)
            self.assertEqual(logica.metros(n),n)
"""},stop)
            assert independiente["ok"],independiente
            informe.update(ok=True,funciones_cambiadas=cambiadas,consultas_tras_cambio=llamadas,
                           original_intacto=True,independiente=independiente)
        except Exception as exc:
            informe["error"]=str(exc)
            raise
        finally:
            try:
                activos=pf.inventario("ps")
                if activos and activos[0]["modelKey"]!=original:
                    e.cambiar(original,{original,segundo})
                elif not activos:
                    e.cargar(original)
            finally:
                e.guardar(destino,informe)
    return informe


if __name__=="__main__":
    ejecutar()
