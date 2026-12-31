"""Tareas y pruebas independientes derivadas del pedido de un proyecto modular."""
import ast
import re
from dataclasses import dataclass

import modulos
from local import Aviso


@dataclass(frozen=True)
class Tarea:
    clave:str
    titulo:str
    archivo:str
    funcion:str
    depende:tuple=()


def ejemplos(plan):
    """Extraer solo pares explícitos nombre(literales) = literal, nunca ejecutar el texto."""
    if plan.version<4:return []
    pares=[]
    for m in re.finditer(r"\b([a-zA-Z_]\w{0,48})\(([^()\n]{0,128})\)\s*(?:==?|->|→)\s*([^\n;·]{1,128})",plan.pedido):
        try:
            args=ast.literal_eval("["+m[2]+"]")
            valor=ast.literal_eval(m[3].rstrip(". "))
        except (SyntaxError,ValueError,TypeError,RecursionError):continue
        if len(args)>8 or any(type(v) not in (str,int,float,bool,type(None)) for v in args+[valor]):continue
        if any(isinstance(v,float) and not (-1e308<=v<=1e308) for v in args+[valor]):continue
        pares.append((m[1],args,valor))
    return pares


def contradiccion(plan):
    """Señalar discrepancias comprobables antes de redactar código o cambiar una expectativa."""
    from decimal import Decimal
    if plan.tipo!="modular":return ""
    vistos={}
    for nombre,args,valor in ejemplos(plan):
        clave=(nombre,repr(args))
        if clave in vistos and vistos[clave]!=valor:
            return f"Hay dos resultados para {nombre}({', '.join(map(repr,args))}). Indica cuál debe usarse."
        vistos[clave]=valor
        if len(args)!=1 or any(type(x) not in (int,float) for x in (args[0],valor)):continue
        patron=r"\b"+re.escape(nombre)+r"\(\w+\) que multiplica por (cien|mil|diez|\d+)(?=\s+y\s+\w+\(|[.;]|$)"
        regla=re.search(patron,plan.pedido,re.I)
        if not regla:continue
        n=regla[1].lower()
        factor={"diez":"10","cien":"100","mil":"1000"}.get(n,n)
        if len(factor)>10 or len(str(args[0]))>15:continue
        esperado=Decimal(str(args[0]))*Decimal(factor)
        if esperado!=Decimal(str(valor)):
            return f"El ejemplo {nombre}({args[0]}) dice {valor} y la multiplicación indicada da {esperado}. Corrige la regla o el ejemplo antes de crear archivos."
    return ""


def objetivos(plan):
    subtareas=[]
    if "datos.py" in dict(plan.archivos):
        subtareas.append(("Primer uso","Comprobar la lectura sin archivo previo y la conservación de registros."))
    if "consultas.py" in dict(plan.archivos):
        for nombre,(op,g,v) in modulos.resumenes(plan).items():
            subtareas.append((nombre,f"Contrastar {op} de {v} por {g} con grupos distintos y una colección vacía."))
    for fun,args,valor in ejemplos(plan):
        subtareas.append((fun,f"Comprobar {fun}({', '.join(map(repr,args))}) = {valor!r}."))
    return subtareas


def tabla(plan,src):
    """El identificador de cada prueba se vincula a una sola tarea responsable."""
    nombres=modulos.funciones(ast.parse(src["logica.py"]))
    tareas={}
    def agregar(k,t,a,f="",deps=()):
        if k in tareas or any(d not in tareas for d in deps):raise Aviso("Dependencias de tareas incompatibles.")
        tareas[k]=Tarea(k,t,a,f,deps)
    agregar("logica","Reglas del proyecto","logica.py",next(iter(nombres)) if len(nombres)==1 else "")
    for i,(nombre,_,_) in enumerate(ejemplos(plan)):
        if nombre not in nombres:raise Aviso("Falta la función del ejemplo solicitado · "+nombre)
        agregar("ejemplo_"+str(i),"Ejemplo de "+nombre,"logica.py",nombre)
    if "datos.py" in src:
        agregar("inicio","Primera lectura","datos.py","leer")
        agregar("datos","Guardar y volver a leer","datos.py","",("inicio",))
    if "consultas.py" in src:
        for i,(f,(op,g,v)) in enumerate(modulos.resumenes(plan).items()):
            agregar("consulta_"+str(i),f"{op} de {v} por {g}","consultas.py",f)
    agregar("menu","Conectar el menú","principal.py","main",tuple(tareas))
    return tareas


# Código de los controles que se ejecuta únicamente en el intérprete invitado.
DATOS='''
    def test_datos(self):
        import io,datos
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
        muestras=[{k:'uña, "A"' for k in CAMPOS},{k:"B" for k in CAMPOS}]
        with patch("builtins.open",abrir),patch("io.open",abrir):
            for filas in ([],muestras):
                datos.guardar("prueba",filas)
                self.assertEqual(datos.leer("prueba"),filas)
'''

MENU='''
    def test_menu(self):
        import principal,datos,logica
        from unittest.mock import patch
        from contextlib import ExitStack
        with ExitStack() as pila:
            anterior=[{"antes":"registro"}]
            nuevo={"despues":"registro"}
            pila.enter_context(patch.object(datos,"leer",return_value=anterior))
            guardar=pila.enter_context(patch.object(datos,"guardar"))
            crear=pila.enter_context(patch.object(logica,"crear_registro",return_value=nuevo))
            consultas=[]
            for nombre in CONSULTAS:
                import consultas as mod
                consultas.append(pila.enter_context(patch.object(mod,nombre,return_value=nombre)))
            entradas=["1"]+["2"]*CANTIDAD+[str(i+2) for i in range(len(consultas))]+["0"]
            pedir=pila.enter_context(patch("builtins.input",side_effect=entradas))
            ver=pila.enter_context(patch("builtins.print"))
            principal.main()
            self.assertEqual(pedir.call_count,len(entradas))
            crear.assert_called_once()
            guardar.assert_called_once()
            self.assertEqual(guardar.call_args.args[1],anterior+[nuevo])
            for f in consultas:
                f.assert_called_once_with(anterior)
                ver.assert_any_call(f.return_value)
'''


def pruebas_de_ejemplos(plan):
    casos=ejemplos(plan)
    if len(casos)<2:return None
    lineas=["import unittest","import logica","","class RequisitosExplicitos(unittest.TestCase):"]
    for i,(fun,args,valor) in enumerate(casos):
        if fun.startswith("_") or not fun.isidentifier():return None
        lineas.extend([f"    def test_ejemplo_{i}(self):",
                       f"        self.assertEqual(logica.{fun}({', '.join(map(repr,args))}), {valor!r})",""])
    return "\n".join(lineas)


def pruebas(plan,src):
    """Controles funcionales separados de los redactados por la IA."""
    controles=[]
    explicitos=pruebas_de_ejemplos(plan)
    for i,(f,args,esperado) in enumerate(ejemplos(plan) if explicitos!=src["pruebas.py"] else []):
        controles.append(f"""
    def test_ejemplo_{i}(self):
        import logica
        self.assertEqual(getattr(logica,{f!r})(*{args!r}),{esperado!r})
""")
    if "datos.py" in src:
        lector=modulos.funciones(ast.parse(src["datos.py"]))
        campos=modulos.campos(src)
        if (campos and campos==modulos.solicitados(plan.pedido) and "leer" in lector and "guardar" in lector
                and any(x in dict(plan.archivos)["datos.py"] for x in ("CSV","JSON"))
                and [x.arg for x in lector["guardar"].args.args]==["ruta","registros"]
                and not any(isinstance(n,ast.Attribute) and n.attr in ("exists","is_file") for n in ast.walk(lector["leer"]))):
            controles.append(DATOS.replace("CAMPOS",repr(campos)))
    reglas=modulos.resumenes(plan) if "consultas.py" in src else {}
    for i,(f,(op,g,v)) in enumerate(reglas.items()):
        filas=[{g:"A",v:"9"},{g:"B",v:"21"},{g:"A",v:"100"},{g:"A",v:"5"}]
        esperado={"A":{"media":38,"maximo":100,"minimo":5,"suma":114}[op],"B":21}
        controles.append(f"""
    def test_consulta_{i}(self):
        import consultas
        funcion=getattr(consultas,{f!r})
        self.assertEqual(funcion([]),{{}})
        self.assertEqual(funcion({filas!r}),{esperado!r})
""")
    if "datos.py" in src and "principal.py" in src and (reglas or "consultas.py" not in src):
        # Los menús arbitrarios pueden tener otras opciones. Probar solo el protocolo del ensamblador.
        mod={k:v for k,v in src.items() if k in ("logica.py","consultas.py","datos.py")}
        if modulos.enlazar(plan,mod) and "opcion = input(" in src["principal.py"]:
            cantidad=len(modulos.funciones(ast.parse(src["logica.py"]))["crear_registro"].args.args)
            controles.append(MENU.replace("CONSULTAS",repr(list(reglas))).replace("CANTIDAD",str(cantidad)))
    if not controles:return ""
    return "\nimport unittest as _ut_lumbre\nclass _LumbreTareas(_ut_lumbre.TestCase):\n"+"".join(controles)


def atribuir(caso):
    if caso.startswith("pruebas.RequisitosExplicitos.test_ejemplo_"):return caso.split(".test_",1)[1]
    if caso=="pruebas._LumbrePrimerUso.test_primera_lectura":return "inicio"
    if caso=="pruebas._LumbreEnteros.test_limites":return "logica"
    if caso.startswith("pruebas._LumbreTareas.test_"):return caso.split(".test_",1)[1]
    return "logica"


def diagnostico(resultado,tabla):
    estados=resultado.get("casos",{})
    if not estados or resultado["limite"] or "omitido" in estados.values():
        raise Aviso("No se pudieron verificar los casos en el laboratorio. Conservé el original.\n"+resultado["detalle"][-300:])
    grupos={}
    for caso,estado in estados.items():
        tarea=atribuir(caso)
        if tarea not in tabla:raise Aviso("La prueba no se corresponde con una tarea del plan.")
        grupos.setdefault(tarea,{})[caso]=estado
    return {k:grupos[k] for k in tabla if k in grupos}


def pendientes(grupos):
    return {k for k,g in grupos.items() if set(g.values())!={"ok"}}


def validar_progreso(antes,despues,tarea):
    prev=antes["casos"]
    post=despues.get("casos",{})
    if prev.keys()!=post.keys() or antes["total"]!=despues["total"] or despues["limite"]:
        raise Aviso("La revisión no pasó el mismo conjunto de pruebas. Conservé el original.")
    if any(post[k]!="ok" for k in prev if prev[k]=="ok" or atribuir(k)==tarea):
        raise Aviso("La corrección no pasó los mismos casos. Conservé el original.\n"+despues["detalle"][-300:])


def destino_logica(tarea,casos,src):
    if tarea.funcion:return tarea.funcion
    metodos={c.rsplit(".",1)[-1] for c,v in casos.items() if v!="ok"}
    funciones=modulos.funciones(ast.parse(src["logica.py"]))
    referencias=set()
    arbol=ast.parse(src["pruebas.py"])
    aliases={a.asname or a.name for n in arbol.body if isinstance(n,ast.Import) for a in n.names if a.name=="logica"}
    directas={a.asname or a.name:a.name for n in arbol.body if isinstance(n,ast.ImportFrom) and n.module=="logica" for a in n.names}
    for f in ast.walk(arbol):
        if not isinstance(f,ast.FunctionDef) or f.name not in metodos:continue
        for llamada in ast.walk(f):
            if not isinstance(llamada,ast.Call):continue
            expr=llamada.func
            if isinstance(expr,ast.Attribute) and isinstance(expr.value,ast.Name) and expr.value.id in aliases:
                referencias.add(expr.attr)
            if isinstance(expr,ast.Name) and expr.id in directas:referencias.add(directas[expr.id])
    if len(referencias)==1 and referencias<=funciones.keys():return next(iter(referencias))
    raise Aviso("No pude atribuir el fallo a una sola función. No modifiqué las demás.")


def sustituir(original,nueva,nombre):
    """La única región editable es el cuerpo de la función que falló."""
    anterior=modulos.funciones(ast.parse(original)).get(nombre)
    try:
        propuesta=ast.parse(nueva)
    except (ValueError,SyntaxError,RecursionError) as exc:
        raise Aviso("La revisión propuesta no es Python válido.") from exc
    candidatas=[f for f in propuesta.body if isinstance(f,ast.FunctionDef) and f.name==nombre]
    if not anterior or len(candidatas)!=1 or anterior.decorator_list or candidatas[0].decorator_list:
        raise Aviso("La revisión no conservó una única función con el nombre esperado.")
    candidata=candidatas[0]
    if ast.dump(anterior.args)!=ast.dump(candidata.args):raise Aviso("La revisión cambió los parámetros. Conservé las firmas originales.")
    # Reconstruir únicamente el cuerpo. Ignorar otros cambios remitidos por el modelo.
    cuerpo=candidata.body[int(ast.get_docstring(candidata) is not None):]
    if not cuerpo:raise Aviso("La propuesta dejó vacía la función.")
    anterior.body=anterior.body[:int(ast.get_docstring(anterior) is not None)]+cuerpo
    lineas=original.splitlines(keepends=True)
    lineas[anterior.lineno-1:anterior.end_lineno]=[ast.unparse(anterior)+"\n"]
    return "".join(lineas)


def estructura(src):
    arbol=ast.parse(src)
    firmas={n.name:ast.dump(n.args) for n in arbol.body if isinstance(n,ast.FunctionDef)}
    imports=sorted(ast.dump(n) for n in ast.walk(arbol) if isinstance(n,(ast.Import,ast.ImportFrom)))
    return firmas,imports


def proponer(plan,src,tarea,casos,consultar):
    import laboratorio
    archivo=tarea.archivo
    actual=src[archivo]
    estado=set(casos.values())
    if tarea.clave=="inicio" and "ausente" in estado:
        return laboratorio.reparar_inicio(actual),"inicio"
    if tarea.clave=="datos":
        return modulos.proteger_cabecera(plan,actual,src),"columnas"
    if tarea.clave=="menu":
        mod={k:v for k,v in src.items() if k in ("logica.py","datos.py","consultas.py")}
        return modulos.enlazar(plan,mod),"vinculo"
    if tarea.clave.startswith("consulta_"):
        regla=modulos.resumenes(plan)[tarea.funcion]
        nueva=modulos.cuerpo_consulta(tarea.funcion,regla)
        return sustituir(actual,nueva,tarea.funcion),"agrupacion"
    if tarea.clave=="logica" and "entero" in estado:
        return laboratorio.reparar_enteros(plan,actual),"enteros"
    if archivo=="logica.py" and estado<={"ok","fallo","error"}:
        nombre=destino_logica(tarea,casos,src)
        return sustituir(actual,consultar(nombre),nombre),"logica"
    raise Aviso("El diagnóstico no permite una corrección automática de "+tarea.titulo+".")

