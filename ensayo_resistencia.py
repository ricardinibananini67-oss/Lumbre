"""Ensayo acotado de fallos combinados sobre un proyecto sintético ya generado."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import ast
import json
import random
from unittest.mock import patch
import pruebas_transferencia as f
import proyectos as p
import modulos as m
import laboratorio as lab
import perfiles
import ensayo_tareas as e


def ejecutar():
    registro=json.loads((e.RAIZ/"20261230-123807"/"parque.json").read_text("utf8"))
    plan=p.planear(" · ".join(registro["pedidos"]))
    base=registro["modulos"]
    base["consultas.py"]=m.construir_consulta(plan,base)
    base["principal.py"]=m.enlazar(plan,{k:v for k,v in base.items() if k in ("logica.py","datos.py","consultas.py")})
    assert base["consultas.py"] and base["principal.py"]
    funciones=m.funciones(ast.parse(base["consultas.py"]))
    reglas=m.resumenes(plan)
    informe=[]
    rng=random.Random(20261230)
    destino=e.RAIZ/"resistencia.json"
    previos=json.loads(destino.read_text("utf8")) if "--reanudar" in sys.argv else []
    if not isinstance(previos,list) or len(previos)>16:
        raise ValueError("El registro de rondas no es válido.")
    for ronda in range(16):
        x=f.Transferencia()
        try:
            x.setUp()
            x.aprobar.return_value=True
            src=base.copy()
            nombres=list(reglas)
            elegidos=rng.sample(nombres,1+ronda%3)
            if ronda<len(previos):
                anterior=previos[ronda]
                if (anterior["ronda"]!=ronda+1 or anterior["consultas_danadas"]!=elegidos
                        or anterior["menu_danado"]!=(ronda%2==1)
                        or not anterior["original_intacto"] or not anterior["independiente"]):
                    raise ValueError("La ronda guardada no coincide con el ensayo.")
                informe.append(anterior)
                continue
            for nombre in elegidos:
                fun=funciones[nombre]
                cuerpo=ast.get_source_segment(src["consultas.py"],fun)
                roto=cuerpo.replace("sum(valores) / len(valores)","sum(valores)")
                if roto==cuerpo:
                    roto=cuerpo.replace("min(valores)","max(valores)") if "min(valores)" in cuerpo else cuerpo.replace("max(valores)","min(valores)") if "max(valores)" in cuerpo else cuerpo.replace("sum(valores)","min(valores)")
                assert roto!=cuerpo
                src["consultas.py"]=src["consultas.py"].replace(cuerpo,roto,1)
            menu_roto=ronda%2==1
            if menu_roto:
                src["principal.py"]=src["principal.py"].replace("elif opcion == '2':","elif opcion == '99':",1)
                assert src["principal.py"]!=base["principal.py"]
            estado={}
            def enviar(k,v="",**kw):
                if k=="project":estado.update(kw)
            with patch.object(p,"generar",side_effect=lambda plan,n,*a:src.get(n,"# Documento de prueba\n")):
                p.construir(plan,"",enviar,x.stop)
            ident=estado["ref"]
            def huellas(i):
                return {z.name:(p.huella(z.read_bytes()),z.stat().st_mtime_ns)
                        for z in p.carpeta(i).iterdir() if z.is_file()}
            antes=huellas(ident)
            perfiles.iniciar(perfiles.Config(modelo="modelo-de-prueba"))
            with patch.object(p,"preguntar",side_effect=AssertionError("La reparación es determinista")):
                p.laboratorio_proyecto(ident,enviar,x.stop)
            assert huellas(ident)==antes
            nuevo={}
            p.inspeccion(estado["ref"],nuevo)
            def arboles(s):
                return {n:ast.dump(v) for n,v in m.funciones(ast.parse(s)).items()}
            anterior=arboles(src["consultas.py"])
            posterior=arboles(nuevo["consultas.py"])
            assert {n for n in anterior if anterior[n]!=posterior[n]}==set(elegidos)
            assert nuevo["logica.py"]==src["logica.py"]
            assert nuevo["datos.py"]==src["datos.py"]
            assert nuevo["pruebas.py"]==src["pruebas.py"]
            if not menu_roto:assert nuevo["principal.py"]==src["principal.py"]
            r=lab.probar(nuevo|{"pruebas.py":e.independientes("parque")},x.stop)
            assert r["ok"],r
            informe.append({"ronda":ronda+1,"consultas_danadas":elegidos,"menu_danado":menu_roto,
                            "original_intacto":True,"independiente":r["ok"]})
            temporal=destino.with_suffix(".tmp")
            temporal.write_text(json.dumps(informe,indent=2,ensure_ascii=False),"utf8")
            temporal.replace(destino)
            print("Ronda",ronda+1,"correcta",flush=True)
        finally:x.doCleanups()


if __name__=="__main__":
    ejecutar()
