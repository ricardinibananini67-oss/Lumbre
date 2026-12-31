"""Plan de archivos, contratos y revisión estática de proyectos Python libres."""
import ast
import builtins
import codecs
import inspect
import io
import keyword
import tokenize
import re
import symtable
import sys
from acciones import simple
from local import Aviso

LIBRE=re.compile(r"\b(?:desde (?:cero|0)|sin (?:usar |utilizar )?(?:las |ninguna )?plantillas?|sin (?:una )?base previa|por modulos|modular|varios (?:modulos|archivos)|en modulos)\b")
DATOS=re.compile(r"\b(?:json|csv|sqlite\w*|persist\w*|base de datos|guarda\w*|almacena\w*|export\w*|importa\w*|lee\w* (?:un |el )?archivo)\b")
CONSULTA=re.compile(r"\b(?:filtr\w*|busca\w*|busqueda\w*|encontra\w*|consult\w*|report\w*|agrup\w*|resum\w*|ordena\w*|estadistic\w*|informe\w*|promedi\w*|(?:maximo|minimo|media|suma) por)\b")
PRUEBAS=re.compile(r"\b(?:pruebas?|tests?|unittest)\b")
SIN_PRUEBAS=re.compile(r"\b(?:sin|no (?:incluyas|agregues|generes)) (?:las )?(?:pruebas?|tests?)\b")
SIN_DATOS=re.compile(r"\b(?:solo en memoria|sin (?:persistencia|guardar datos|almacenamiento|escribir en disco))\b")
SIN_EXPORTAR=re.compile(r"\b(?:sin (?:la )?export\w*|no export\w*)\b")

def positivo(texto):
    t=simple(texto)
    t=re.sub(r"\b(?:sin guardar(?:los?|las?)?|no (?:los? |las? )?guardes)\b"," ",t)
    t=re.sub(r"\b(?:sin|no (?:uses|quiero|incluyas)) (?:usar )?(?:csv|json|sqlite|export\w*(?: (?:en |a )?(?:csv|json|excel|pdf))?|interfaz|grafic\w*|filtr\w*|guardar datos|persistencia|almacenamiento)\b"," ",t)
    return t

def aplica(t):
    if re.search(r"\b(?:un solo archivo|archivo unico|solo un archivo|sin modulos|un unico archivo)\b",t):
        return False
    return bool(LIBRE.search(t) or DATOS.search(positivo(t)) or PRUEBAS.search(t) or CONSULTA.search(positivo(t)))

def estructura(t,agregados=True,multiples=True):
    limpio=positivo(t)
    archivos=[("logica.py","Implementar las operaciones y validaciones del pedido con funciones independientes.")]
    if DATOS.search(limpio) and not SIN_DATOS.search(t):
        tipos=list(dict.fromkeys(re.findall(r"\b(?:json|csv|sqlite3?)\b",limpio)))
        formato=" y ".join(x.upper() for x in tipos) or "el formato solicitado"
        archivos.append(("datos.py","Separar el acceso a datos en "+formato+" y preservar datos previos."))
    if (CONSULTA.search(limpio) or (agregados and agrupacion(t)) or (multiples and metricas(t))) and ("datos.py" in dict(archivos) or re.search(r"\b(?:registr\w*|agrega\w*|anad\w*|crea\w* registros)\b",limpio)):
        archivos.append(("consultas.py","Resolver las consultas solicitadas sobre datos en memoria, incluidos resultados vacíos."))
    nombres=[n for n,_ in archivos]
    lista=", ".join(nombres[:-1])+" y "+nombres[-1] if len(nombres)>1 else nombres[0]
    archivos.append(("principal.py","Conectar la interfaz con "+lista+" y verificar los argumentos de cada llamada."))
    if PRUEBAS.search(t) and not SIN_PRUEBAS.search(t):
        archivos.append(("pruebas.py","Preparar pruebas de la lógica con datos de ejemplo aislados, sin iniciar la aplicación."))
    return tuple(archivos)+(("REVISION.md","Revisar requisitos, dependencias y casos pendientes."),("LEEME.md","Documentar el alcance y la estructura."))

def funciones(arbol):
    return {n.name:n for n in arbol.body if isinstance(n,ast.FunctionDef) and not n.name.startswith("_")}

def campos(previos):
    if "logica.py" not in previos:return ()
    for f in funciones(ast.parse(previos["logica.py"])).values():
        for n in ast.walk(f):
            if isinstance(n,ast.Return) and isinstance(n.value,ast.Dict) and n.value.keys and all(
                    isinstance(k,ast.Constant) and isinstance(k.value,str) for k in n.value.keys):
                return tuple(k.value for k in n.value.keys)
    return ()

def solicitados(pedido):
    """Extrae listas de campos explícitos o una magnitud agrupada. No asigna valores."""
    t=simple(pedido)
    lista=re.search(r"\b(?:con|campos:?|registra(?:r)?) ((?:[a-z]+, ){1,6}[a-z]+ y [a-z]+)(?=[.,;·]|$)",t)
    if lista:
        nombres=re.split(r", | y ",lista[1])
        if not any(s in ("json","csv","filtros","pruebas","exportacion","interfaz","busqueda","resumen") for s in nombres):
            return tuple(dict.fromkeys(nombres))
    medicion=re.search(r"\b(?:lecturas?|mediciones?|medidas?) de ([a-z]+) por ([a-z]+)\b",t)
    if medicion:return (medicion[2],medicion[1])
    return ()

def promedio(pedido):
    t=simple(pedido)
    return bool(re.search(r"\bpromedi\w*",t) and re.search(r"\b(?:lecturas?|mediciones?|medidas?) de [a-z]+ por [a-z]+\b",t))

def enteros_positivos(pedido):
    return set(re.findall(r"\b([a-z_]+) enter[oa]s? positiv[oa]s?\b",simple(pedido)))

def enteros_desde_cero(pedido):
    return set(re.findall(r"\b([a-z_]+) enter[oa]s? (?:desde (?:cero|0)|no negativ[oa]s?|mayor(?:es)? o igual(?:es)? a (?:cero|0))\b",simple(pedido)))

def agrupacion(pedido):
    """Una operación declarada sobre una única magnitud y una clave inequívoca."""
    t=positivo(pedido)
    if re.search(r"\b(?:filtr\w*|busca\w*|ponderad\w*|movil|redonde\w*|orden\w*|excepto|mayor\w*|menor\w*|ultim\w*|semanal\w*|mensual\w*|diari\w*|mediana\w*|grafica\w*|desviacion\w*|rango\w*)\b",t):return None
    operaciones={"promedio":"media","media":"media","suma":"suma","maximo":"maximo","minimo":"minimo"}
    ops=re.findall(r"\b(promedio|media|suma|maximo|minimo)\b",t)
    if len(ops)!=1:return None
    grupos=set(re.findall(r"\bpor (?:cada )?([a-z]+)\b",t))
    if len(grupos)!=1:return None
    grupo=grupos.pop()
    campo=re.search(r"\b(?:promedio|media|suma|maximo|minimo) de (?:la |el )?([a-z]+) por\b",t)
    columnas=solicitados(t)
    if not campo and len(columnas)!=2:return None
    valor=campo[1] if campo else next((x for x in columnas if x!=grupo),None)
    if not valor or valor==grupo or (not campo and grupo not in columnas):return None
    return operaciones[ops[0]],grupo,valor

def metricas(pedido):
    """Una entrada por operación explícita, sin completar campos ambiguos."""
    t=positivo(pedido)
    if re.search(r"\b(?:sin (?:sumar|calcular)|no (?:sumar|calcu\w*)|filtr\w*|busca\w*|ponderad\w*|movil|redonde\w*|orden\w*|excepto|mayor\w*|menor\w*|ultim\w*|semanal\w*|mensual\w*|diari\w*|mediana\w*|grafica\w*|desviacion\w*|rango\w*)\b",t):return ()
    declaradas=re.findall(r"\b(promedio|media|suma|maximo|minimo) de (?:la |el )?([a-z]+) por (?:cada )?([a-z]+)\b",t)
    if len(declaradas)<2 or len(declaradas)!=len(re.findall(r"\b(?:promedio|media|suma|maximo|minimo)\b",t)):return ()
    claves=set(solicitados(t))
    if any(a==b or not {a,b}<=claves for _,a,b in declaradas):return ()
    return tuple(dict.fromkeys(("media" if op=="promedio" else op,b,a) for op,a,b in declaradas))

def resumenes(plan):
    varias=metricas(plan.pedido) if plan.version>=4 else ()
    if varias:return {op+"_"+v+"_por_"+g:(op,g,v) for op,g,v in varias}
    una=agrupacion(plan.pedido)
    return {"consultar":una} if una else {}

def construir_consulta(plan,previos):
    reglas=resumenes(plan)
    if not reglas or any(not {g,v}<=set(campos(previos)) for op,g,v in reglas.values()):return None
    return "from math import isfinite\n\n"+"\n".join(cuerpo_consulta(nombre,regla) for nombre,regla in reglas.items())

def cuerpo_consulta(nombre,regla):
    operacion,grupo,valor=regla
    expresion={"media":"sum(valores) / len(valores)","suma":"sum(valores)",
               "maximo":"max(valores)","minimo":"min(valores)"}[operacion]
    lineas=[f"def {nombre}(registros):",
            '    """Devuelve un diccionario de '+operacion+' de '+valor+' por '+grupo+'."""',
            "    grupos = {}","    for fila in registros:",
            "        clave = fila["+repr(grupo)+"]",
            "        valor = float(fila["+repr(valor)+"])",
            "        if not isfinite(valor):","            raise ValueError('El valor debe ser finito.')",
            "        grupos.setdefault(clave, []).append(valor)",
            "    return {clave: "+expresion+" for clave, valores in grupos.items()}"]
    return "\n".join(lineas)+"\n"

def enlazar(plan,previos):
    """Construye las llamadas de consola desde las firmas, solo para contratos compatibles."""
    t=LIBRE.sub(" ",positivo(plan.pedido))
    if not {"logica.py","datos.py"}<=previos.keys() or re.search(
            r"\b(?:grafica|interfaz|gui|ventana|web|api|editar|modificar|eliminar|borrar|export\w*|actualiza\w*|devol\w*|sqlite|login)\b",t):
        return None
    tipos=set(re.findall(r"\b(?:json|csv)\b",t))
    if len(tipos)!=1:return None
    disponibles={archivo[:-3]:funciones(ast.parse(fuente)) for archivo,fuente in previos.items() if archivo.endswith(".py")}
    if set(disponibles["logica"])!={"crear_registro"} or set(disponibles["datos"])!={"leer","guardar"}:return None
    if "consultas" in disponibles and set(disponibles["consultas"]) not in ({"consultar"},set(resumenes(plan))):return None
    crear=disponibles["logica"]["crear_registro"]
    if not crear.args.args or not campos(previos):return None
    try:
        firma(disponibles["datos"]["leer"]).bind(None)
        firma(disponibles["datos"]["guardar"]).bind(None,None)
    except TypeError:return None
    args_guardar=disponibles["datos"]["guardar"].args.args
    if len(args_guardar)!=2 or args_guardar[0].arg not in ("ruta","archivo","path"):return None
    filtro=re.search(r"\b(?:busca\w*|filtr\w*|consulta\w*|busqueda|encontrar) por ([a-z]+(?: (?:y|o) [a-z]+)*)\b",t)
    def accion(modulo,funcion,iniciales):
        f=disponibles[modulo][funcion]
        a=f.args
        if a.posonlyargs or a.kwonlyargs or a.vararg or a.kwarg or len(a.args)<len(iniciales):return None
        argumentos=list(iniciales)
        for i,param in enumerate(a.args[len(iniciales):],len(iniciales)):
            opcional=i>=len(a.args)-len(a.defaults)
            if opcional:
                if not re.search(r"\b"+param.arg+r"\b",t):continue
                if modulo=="consultas" and filtro and param.arg not in filtro[1].split():continue
            etiqueta=param.arg.replace("_"," ").capitalize()+" · "
            valor="input("+repr(etiqueta)+").strip()"
            tipo=ast.unparse(param.annotation) if param.annotation else ""
            if tipo in ("int","float"):valor=tipo+"("+valor+")"
            elif modulo=="logica" and param.arg in enteros_positivos(plan.pedido)|enteros_desde_cero(plan.pedido):
                valor="int("+valor+")"
            elif modulo=="logica" and promedio(t) and len(solicitados(t))==2 and param.arg==solicitados(t)[1]:
                valor="float("+valor+")"
            argumentos.append(param.arg+"="+valor)
        return modulo+"."+funcion+"("+", ".join(argumentos)+")"
    registrar=accion("logica","crear_registro",[])
    if not registrar:return None
    origen=["import "+mod for mod in disponibles]
    flujo=[("Registrar",["nuevo = "+registrar,"datos.guardar(ruta, registros + [nuevo])","print('Registro guardado.')"])]
    if "consultas" in disponibles:
        for nombre in disponibles["consultas"]:
            consultar=accion("consultas",nombre,["registros"])
            if not consultar:return None
            flujo.append((nombre.replace("_"," ").capitalize(),["print("+consultar+")"]))
    menu="    ".join(f"{i} {nombre}" for i,(nombre,_) in enumerate(flujo,1))+"    0 Salir   "
    origen.extend(["","def main():","    ruta = 'registros."+tipos.pop()+"'", "    while True:",
                   "        opcion = input("+repr(menu)+").strip()","        if opcion == '0':","            return",
                   "        try:","            registros = datos.leer(ruta)"])
    for i,(_,pasos) in enumerate(flujo,1):
        origen.append("            "+("if" if i==1 else "elif")+" opcion == "+repr(str(i))+":")
        origen.extend("                "+paso for paso in pasos)
    origen.extend(["            else:","                print('Elige una opción del menú.')",
                   "        except (ValueError, TypeError, OSError, KeyError) as error:","            print('No se completó la operación.', error)",
                   "","if __name__ == '__main__':","    main()"])
    return "\n".join(origen)+"\n"

def contratos(previos):
    lineas=[]
    esquema=campos(previos)
    if esquema:lineas.append("Claves literales de cada registro devuelto por logica.py: "+repr(esquema))
    for nombre,fuente in previos.items():
        if nombre not in ("logica.py","datos.py","consultas.py"):continue
        lineas.append(nombre+" (usar import "+nombre[:-3]+")")
        for f in funciones(ast.parse(fuente)).values():
            nota=" ".join((ast.get_docstring(f) or "").split())[:90]
            firma=f.name+"("+ast.unparse(f.args)+")"
            lineas.append(firma+" "+nota)
    return "\n".join(lineas)

def contrato_errores(fuente):
    """Describir condiciones de rechazo sin importar ni evaluar el módulo."""
    notas=[]
    for f in funciones(ast.parse(fuente)).values():
        for n in ast.walk(f):
            if isinstance(n,ast.If) and n.body and isinstance(n.body[0],ast.Raise):
                causa=n.body[0].exc
                tipo=causa.func if isinstance(causa,ast.Call) else causa
                if isinstance(tipo,ast.Name):
                    notas.append(f.name+" rechaza "+ast.unparse(n.test)+" con "+tipo.id+".")
            if isinstance(n,ast.ExceptHandler):
                for ret in n.body:
                    if isinstance(ret,ast.Return) and ret.value:
                        notas.append("Atención: "+f.name+" captura "+(ast.unparse(n.type) if n.type else "el error")+
                                     " y en ese caso devuelve "+ast.unparse(ret.value)+" en vez de propagar la excepción.")
    return "\n".join(notas)[:640]

def positivos(pedido):
    t=simple(pedido)
    return re.search(r"\bpositiv[oa]s?\b",t) and not re.search(r"\b(?:negativ[ao]s?|cero|no positiv[ao]s?)\b",t)

def revisar_casos(pedido,fuente,previos=None):
    """Se aplica durante la creación, sin cambiar las pruebas ya guardadas."""
    if not re.search(r"\b(?:mensaje|texto|cadena|descripcion) (?:exact[oa] |de (?:la )?excepcion|de error)",simple(pedido)):
        for llamada in ast.walk(ast.parse(fuente)):
            if not isinstance(llamada,ast.Call):continue
            metodo=getattr(llamada.func,"attr","")
            if metodo=="assertRaisesRegex" or (metodo.startswith("assert") and any(
                    isinstance(x,ast.Attribute) and x.attr=="exception" for x in ast.walk(llamada))):
                raise Aviso("Comprueba el tipo de error con assertRaises. No compares el texto del error si el pedido no lo exige.")
    if previos and campos(previos) and "crear_registro" in funciones(ast.parse(previos.get("logica.py",""))):
        for caso in ast.walk(ast.parse(fuente)):
            if not isinstance(caso,ast.FunctionDef) or not caso.name.startswith("test_"):continue
            variables={n.targets[0].id:n.value for n in ast.walk(caso) if isinstance(n,ast.Assign)
                       and len(n.targets)==1 and isinstance(n.targets[0],ast.Name)}
            for n in ast.walk(caso):
                if not isinstance(n,ast.Call) or not isinstance(n.func,ast.Attribute) or n.func.attr!="assertEqual" or len(n.args)<2:continue
                valores=[variables.get(a.id,a) if isinstance(a,ast.Name) else a for a in n.args[:2]]
                if any(isinstance(a,ast.Call) and getattr(a.func,"attr",getattr(a.func,"id",""))=="crear_registro" for a in valores) and any(isinstance(a,(ast.Tuple,ast.List)) for a in valores):
                    raise Aviso("La prueba compara el registro completo con una tupla o lista. Usa un diccionario con las claves indicadas.")
    if not positivos(pedido):return
    casos=[n for n in ast.walk(ast.parse(fuente)) if isinstance(n,ast.FunctionDef) and n.name.startswith("test_")]
    for caso in casos:
        if not re.search(r"(?:^|_)(?:cero|negativ[oa]s?|invalido|invalida|zero)(?:_|$)",caso.name):continue
        for n in ast.walk(caso):
            if not isinstance(n,ast.Call) or not isinstance(n.func,ast.Attribute) or not n.args:continue
            marca=ast.unparse(n.args[0]).casefold()
            if re.search(r"\b(?:valido|valida|valid|es_valido|es_valida|exito)\b",marca) and (
                    n.func.attr=="assertTrue" or (n.func.attr=="assertEqual" and len(n.args)>1 and
                    isinstance(n.args[1],ast.Constant) and n.args[1].value is True)):
                raise Aviso("La prueba acepta un valor inválido como positivo. Comprueba el rechazo de cero y valores negativos.")

def encargo(plan,nombre,previos):
    docs=contratos(previos)
    if nombre in ("datos.py","consultas.py"):
        claves=campos(previos)
        docs=("Cada registro es un dict con estas claves exactas: "+repr(claves)) if claves else ""
    elif nombre=="pruebas.py":
        docs=contratos({"logica.py":previos["logica.py"]})
        docs+="\n"+contrato_errores(previos["logica.py"])
    roles=dict(plan.archivos)
    if nombre=="logica.py":
        rol="Implementa solo las operaciones de cálculo o gestión pedidas. Devuelve resultados, sin menú ni archivos. Valida entradas con ValueError."
        if "datos.py" in roles:
            rol="Define una función crear_registro con parámetros correspondientes a los campos del pedido. Valida los campos, lanza ValueError si son inválidos y devuelve un diccionario. Las demás operaciones de negocio imprescindibles trabajan en memoria. Sin archivos."
        if "consultas.py" in roles:rol+=" Otro módulo hace las consultas y los resúmenes."
        if plan.version>=4:
            from tareas import ejemplos
            if ejemplos(plan):rol+=" No trunques ni redondees resultados ni impongas restricciones adicionales, salvo petición explícita. Respeta los decimales."
            for fun,args,valor in ejemplos(plan):
                rol+=f" Implementa {fun} con {len(args)} argumentos. Ejemplo de salida exigido: {fun}({', '.join(map(repr,args))}) = {valor!r}. Generaliza la operación, sin codificar ejemplos."
        if "datos.py" in roles and solicitados(plan.pedido):
            claves=solicitados(plan.pedido)
            rol+=" Usa exactamente def crear_registro("+", ".join(claves)+"): y devuelve un dict solo con estas claves "+repr(claves)+". No añadas campos."
            if promedio(plan.pedido) and len(claves)==2:rol+=" La magnitud "+claves[1]+" se recibe como número o texto. Conviértela con float("+claves[1]+") sin strip."
    elif nombre=="datos.py":
        rol="Implementa solo leer(ruta) y guardar(ruta, registros) para una lista de diccionarios en el formato pedido. Archivo inexistente devuelve []. Usa encoding='utf-8'. Sin menú ni clases. Máximo 22 líneas."
        if "CSV" in roles[nombre]:rol+=" Usa el módulo csv, DictReader y DictWriter con cabeceras y newline=''. Debe conservar textos con comas y comillas."
        if "JSON" in roles[nombre]:rol+=" Para JSON usa import json, json.load(archivo) y json.dump(registros, archivo). Guarda una lista completa. Nunca uses eval ni exec."
    elif nombre=="consultas.py":
        rol="Una sola función consultar(registros, ...) para la consulta especificada, con los parámetros de filtro que necesite. Recibe una lista de diccionarios con las mismas claves que logica. Sin archivos, input, print, menú ni clases. Máximo 15 líneas."
        if promedio(plan.pedido):rol+=" Solo consultar(registros). Convierte el valor numérico con float antes de sumar, CSV devuelve texto."
    elif nombre=="principal.py":
        rol=('Escribe la interfaz completa en una función main y llámala bajo if __name__ == "__main__":. '
             'Importa y llama a funciones de CADA módulo listado abajo con sus argumentos exactos. Usa import modulo y modulo.funcion(...). '
             'Sin repetir la lógica, sin datos de ejemplo. Maneja entradas inválidas.')
    else:
        rol="Escribe pruebas unitarias con unittest.TestCase para logica. Usa import logica. Dos métodos test_ con llamadas reales y aserciones. No uses archivos ni input. No importes principal."
        rol+=" Prueba un ejemplo correcto con su resultado calculado por separado y un caso de entrada inválida. Respeta el contrato de errores. Salvo petición expresa, comprueba únicamente el tipo de excepción con assertRaises, sin comparar el texto del mensaje."
        if campos(previos):rol+=" El resultado es un diccionario. Comprueba valores usando las claves exactas, sin convertir a tupla ni a lista."
    if positivos(plan.pedido) and nombre in ("logica.py","pruebas.py"):
        rol+=" Las entradas que el usuario exige positivas deben ser mayores que cero. Cero y valores negativos son inválidos para esos campos."
        if nombre=="logica.py":rol+=" Lanza ValueError directamente al recibir un valor inválido y no captures esa excepción."
    if nombre in ("logica.py","pruebas.py"):
        for campo in sorted(enteros_desde_cero(plan.pedido)):
            rol+=f" {campo} admite cero. Valida que sea int antes del cálculo. Rechaza tanto fracciones como negativos con ValueError."
        for campo in sorted(enteros_positivos(plan.pedido)):
            rol+=f" {campo} debe ser int y mayor que 0. Si {campo} <= 0 o no es un int, se exige ValueError."
    if nombre in ("logica.py","datos.py","consultas.py"):
        rol+=" Sin importaciones locales. Solo funciones públicas, sin ejemplos ni docstrings. Usa identificadores sin espacios."
    if SIN_EXPORTAR.search(simple(plan.pedido)):rol+=" Se excluye cualquier función de exportación."
    mensaje=("Entrega únicamente el contenido completo de "+nombre+" para Python 3.11. Usa biblioteca estándar. "
        "Los archivos los crea Lumbre. No instales ni ejecutes nada. Sin explicaciones externas ni marcadores de posición. "
        "No inventes funciones opcionales, reportes ni campos. Sin anotaciones de tipos. Nombres en español sin tildes. Máximo 45 líneas.")
    objetivo=plan.pedido
    if nombre=="logica.py":
        objetivo=re.sub(r"(?i)(?:[,·]\s*|\by\s+)?\b(?:guardar\w*|almacena\w*|exporta\w*|con persistencia)(?:\s+(?:en|a|como))?\s+(?:json|csv|sqlite)\b"," ",objetivo)
        if "consultas.py" in roles:
            objetivo=re.sub(r"(?i)(?:[,·]\s*|\by\s+)(?:busca|filtr|calcular (?:el |la )?(?:promedio|media|suma|máximo|mínimo)|consult|resum|agrup)[^.;·]*"," ",objetivo)
            if plan.version>=4 and metricas(plan.pedido):
                objetivo=re.sub(r"(?i)\b(?:calcular )?(?:el |la )?(?:promedio|media|suma|máximo|mínimo|maximo|minimo) de [^.;·]*","",objetivo)
        objetivo=re.sub(r"(?i)(?:con|incluye|añade|agrega|y escribe) pruebas?\b","",objetivo)
    elif nombre=="datos.py":
        objetivo=roles[nombre]
    elif nombre=="pruebas.py" and "consultas.py" in roles and plan.version>=4:
        objetivo="Comprobar exclusivamente las funciones de logica.py declaradas abajo. El laboratorio verifica las consultas y el menú por separado. No llames a ninguna otra función del proyecto."
        if "crear_registro" in funciones(ast.parse(previos["logica.py"])):
            objetivo+=" Crea un registro con todos sus campos, comprueba sus valores y rechaza una entrada inválida."
    elif nombre=="consultas.py":
        candidato=re.search(r"(?i)\b(?:buscar|filtrar|encontrar|consultar|calcular el promedio|resumir|agrupar)\b[^.;·]*",objetivo)
        if candidato:objetivo=candidato[0]
    pedido="Objetivo del módulo\n"+objetivo
    if docs:pedido+="\nReferencia para este archivo. Respeta estas claves y firmas.\n"+docs
    pedido+="\nEscribe exclusivamente "+nombre+". "+rol
    return mensaje,pedido

def firma(f):
    a=f.args
    params=[]
    normales=a.posonlyargs+a.args
    for i,n in enumerate(normales):
        tipo=inspect.Parameter.POSITIONAL_ONLY if i<len(a.posonlyargs) else inspect.Parameter.POSITIONAL_OR_KEYWORD
        default=None if i>=len(normales)-len(a.defaults) else inspect.Parameter.empty
        params.append(inspect.Parameter(n.arg,tipo,default=default))
    if a.vararg:params.append(inspect.Parameter(a.vararg.arg,inspect.Parameter.VAR_POSITIONAL))
    for n,d in zip(a.kwonlyargs,a.kw_defaults):
        params.append(inspect.Parameter(n.arg,inspect.Parameter.KEYWORD_ONLY,default=inspect.Parameter.empty if d is None else None))
    if a.kwarg:params.append(inspect.Parameter(a.kwarg.arg,inspect.Parameter.VAR_KEYWORD))
    return inspect.Signature(params)

def comprobar_nombres(fuente,nombre):
    importados=set()
    tabla=symtable.symtable(fuente,nombre,"exec")
    for simbolo in tabla.get_symbols():
        if simbolo.is_assigned() or simbolo.is_imported() or simbolo.is_namespace():importados.add(simbolo.get_name())
    permitidos=importados|set(dir(builtins))|{"__file__","__name__","__package__","__doc__","__spec__","__annotations__","__cached__"}
    def recorrer(bloque):
        for s in bloque.get_symbols():
            if s.is_global() and s.is_referenced() and s.get_name() not in permitidos:
                raise Aviso(f"En {nombre} falta definir o importar {s.get_name()}.")
        for hijo in bloque.get_children():recorrer(hijo)
    recorrer(tabla)

def unir_identificadores(fuente):
    """Corrige únicamente identificadores rotos en declaraciones inequívocas."""
    try:ast.parse(fuente);return fuente
    except SyntaxError:pass
    try:tokens=list(tokenize.generate_tokens(io.StringIO(fuente).readline))
    except (tokenize.TokenError,IndentationError):return fuente
    nombres={t.string for t in tokens if t.type==tokenize.NAME}
    lineas=fuente.splitlines(keepends=True)
    cambios={}
    for i,t in enumerate(tokens):
        if t.type!=tokenize.NAME or keyword.iskeyword(t.string):continue
        if lineas[t.start[0]-1][:t.start[1]].strip() not in ("","def"):continue
        fin=i+1
        while fin<len(tokens) and tokens[fin].type==tokenize.NAME and not keyword.iskeyword(tokens[fin].string):fin+=1
        if not 2<=fin-i<=4 or tokens[fin].start[0]!=t.start[0]:continue
        patron=tuple(tok.string for tok in tokens[i:fin])
        if not (tokens[fin].string=="=" or (tokens[fin].string=="(" and (t.string=="test" or t.string.startswith("test_")))):continue
        nuevo="_".join(patron)
        if nuevo in nombres or nuevo in cambios.values():return fuente
        cambios[patron]=nuevo
    if not cambios:return fuente
    cortes=[]
    for i,t in enumerate(tokens):
        for secuencia,nuevo in cambios.items():
            partes=tokens[i:i+len(secuencia)]
            if tuple(a.string for a in partes)!=secuencia:continue
            if any(a.type!=tokenize.NAME or a.start[0]!=t.start[0] for a in partes):return fuente
            if tokens[i-1].string==".":return fuente
            cortes.append((t.start[0]-1,t.start[1],partes[-1].end[1],nuevo))
    for j,a,b,nuevo in sorted(cortes,reverse=True):
        lineas[j]=lineas[j][:a]+nuevo+lineas[j][b:]
    resultado="".join(lineas)
    try:ast.parse(resultado)
    except SyntaxError:return fuente
    return resultado

def reparar_codificacion(fuente):
    """Limitar el arreglo a literales UTF-8 duplicados en llamadas de archivo."""
    arbol=ast.parse(fuente)
    lineas=fuente.encode("utf8").splitlines(keepends=True)
    cambios=[]
    for llamada in ast.walk(arbol):
        if not isinstance(llamada,ast.Call) or getattr(llamada.func,"id",getattr(llamada.func,"attr","")) not in ("open","read_text","write_text"):continue
        for k in llamada.keywords:
            v=k.value
            if k.arg=="encoding" and isinstance(v,ast.Constant) and isinstance(v.value,str) and v.lineno==v.end_lineno and re.fullmatch(r"(?i)(?:utf[- ]*8?[- ]*)+utf[- ]*8",v.value):
                cambios.append((v.lineno-1,v.col_offset,v.end_col_offset))
    for i,a,b in sorted(cambios,reverse=True):
        lineas[i]=lineas[i][:a]+b"'utf-8'"+lineas[i][b:]
    return b"".join(lineas).decode("utf8")

def vincular_duplicado(fuente,previos):
    """Quitar una reimplementación de una función cuyo contrato ya está cerrado."""
    if "logica.py" not in previos:return fuente
    arbol=ast.parse(fuente)
    originales=funciones(ast.parse(previos["logica.py"]))
    locales=funciones(arbol)
    if "main" not in locales or len(originales)!=1 or len(locales)!=2:return fuente
    nombre,base=next(iter(originales.items()))
    if nombre=="main" or nombre not in locales:return fuente
    copia=locales[nombre]
    if copia.decorator_list or ast.dump(copia.args)!=ast.dump(base.args):return fuente
    if any(isinstance(n,ast.alias) and (n.name=="logica" or (n.asname or n.name)==nombre) for n in ast.walk(arbol)):return fuente
    if any(isinstance(n,ast.Name) and n.id==nombre and isinstance(n.ctx,ast.Store) for n in ast.walk(arbol)):return fuente
    if not any(isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id==nombre for n in ast.walk(locales["main"])):return fuente
    lineas=fuente.splitlines(keepends=True)
    lineas[copia.lineno-1:copia.end_lineno]=["from logica import "+nombre+"\n"]
    return "".join(lineas)

def proteger_cabecera(plan,fuente,previos):
    """Una lista vacía no tiene primera fila. Usa las claves verificadas del registro."""
    if "CSV" not in dict(plan.archivos).get("datos.py","") or "[0]" not in fuente:return fuente
    claves=campos(previos)
    if not claves or set(claves)!=set(solicitados(plan.pedido)):return fuente
    f=funciones(ast.parse(fuente)).get("guardar")
    if not f or len(f.args.args)!=2:return fuente
    filas=f.args.args[1].arg
    escritores=[n for n in ast.walk(f) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute)
                and n.func.attr=="DictWriter" and isinstance(n.func.value,ast.Name) and n.func.value.id=="csv"]
    if len(escritores)!=1:return fuente
    valor=next((kw.value for kw in escritores[0].keywords if kw.arg=="fieldnames"),None)
    if isinstance(valor,ast.Name):
        asignaciones=[n for n in ast.walk(f) if isinstance(n,ast.Assign) and len(n.targets)==1 and
                      isinstance(n.targets[0],ast.Name) and n.targets[0].id==valor.id]
        if len(asignaciones)!=1:return fuente
        valor=asignaciones[0].value
    if not valor or valor.lineno!=valor.end_lineno or ast.unparse(valor)!=filas+"[0].keys()":return fuente
    lineas=fuente.encode("utf8").splitlines(keepends=True)
    linea=lineas[valor.lineno-1]
    b=valor.end_col_offset
    lineas[valor.lineno-1]=linea[:b]+(" if "+filas+" else "+repr(claves)).encode("utf8")+linea[b:]
    return b"".join(lineas).decode("utf8")

def verificar_datos(plan,fuente):
    formato=dict(plan.archivos).get("datos.py","")
    if "JSON" in formato:
        nombres={n.name for n in ast.walk(ast.parse(fuente)) if isinstance(n,ast.alias)}
        if not "json" in nombres and not any(isinstance(n,ast.ImportFrom) and n.module=="json" for n in ast.walk(ast.parse(fuente))):
            raise Aviso("Usa json.load y json.dump para conservar el formato JSON y los caracteres del texto.")
    if "CSV" not in formato:return
    for n in ast.walk(ast.parse(fuente)):
        if isinstance(n,ast.Call) and getattr(n.func,"attr",None)=="split" and n.args and isinstance(n.args[0],ast.Constant) and n.args[0].value==",":
            raise Aviso("El lector CSV perdería campos con comas. Usa csv.DictReader y csv.DictWriter con cabecera.")

def verificar_entradas(pedido,fuente):
    """Evitar incompatibilidades entre las entradas solicitadas y la consola."""
    positivos=enteros_positivos(pedido)
    campos=solicitados(pedido)
    magnitud=campos[1] if promedio(pedido) and len(campos)==2 else None
    for f in funciones(ast.parse(fuente)).values():
        args={p.arg for p in f.args.args}
        for n in ast.walk(f):
            if magnitud in args and isinstance(n,ast.Attribute) and n.attr=="strip" and isinstance(n.value,ast.Name) and n.value.id==magnitud:
                raise Aviso("La magnitud también llega como número. Usa float("+magnitud+") directamente, sin strip.")
            if isinstance(n,ast.Compare) and isinstance(n.left,ast.Name) and n.left.id in args & positivos:
                if isinstance(n.ops[0],ast.Lt) and isinstance(n.comparators[0],ast.Constant) and n.comparators[0].value==0:
                    otros=[v for v in ast.walk(f) if isinstance(v,ast.Compare) and isinstance(v.left,ast.Name) and v.left.id==n.left.id and v!=n]
                    if not otros:raise Aviso("Para un entero positivo debes rechazar también cero. Usa "+n.left.id+" <= 0.")

def reparar_firma(fuente):
    # Solo reconstruir paréntesis ausentes en una definición simple y no ambigua.
    try:ast.parse(fuente)
    except SyntaxError as exc:
        if not exc.lineno:return fuente
        lineas=fuente.splitlines(keepends=True)
        if not 1<=exc.lineno<=len(lineas):return fuente
        linea=lineas[exc.lineno-1]
        filas=re.fullmatch(r"([ \t]*[a-zA-Z_]\w*\.writerows)[ \t]+([a-zA-Z_]\w*)\)?([ \t\r\n]*)",linea)
        if filas and "csv.DictWriter(" in fuente:
            lineas[exc.lineno-1]=filas[1]+"("+filas[2]+")"+filas[3]
            candidato="".join(lineas)
            try:ast.parse(candidato)
            except (ValueError,SyntaxError,RecursionError):return fuente
            return candidato
        # Solo llamadas a json de forma conocida con cierre presente, sin inventar argumentos.
        llamada=re.fullmatch(r"([ \t]*json\.dump)[ \t]+([a-zA-Z_]\w*,[ \t]*[a-zA-Z_]\w*(?:,\s*(?:indent=\d+|ensure_ascii=(?:True|False)))*)\)([ \t\r\n]*)",linea)
        if llamada and "unmatched ')'" in exc.msg:
            lineas[exc.lineno-1]=llamada[1]+"("+llamada[2]+")"+llamada[3]
            candidato="".join(lineas)
            try:ast.parse(candidato)
            except (ValueError,SyntaxError,RecursionError):return fuente
            return candidato
        m=re.fullmatch(r"([ \t]*def [a-zA-Z_]\w*)[ \t]+([a-zA-Z_]\w*(?:[ \t]*,[ \t]*[a-zA-Z_]\w*)*)\)?:(\s*)",linea)
        if not m:return fuente
        lineas[exc.lineno-1]=m[1]+"("+m[2]+"):"+m[3]
        candidato="".join(lineas)
        try:ast.parse(candidato)
        except (ValueError,SyntaxError,RecursionError):return fuente
        return candidato
    except (ValueError,RecursionError):pass
    return fuente

def revisar(plan,nombre,fuente,previos):
    if not nombre.endswith(".py"):return
    try:
        arbol=ast.parse(fuente,feature_version=(3,11))
        comprobar_nombres(fuente,nombre)
        _revisar(plan,nombre,arbol,previos)
    except (SyntaxError,ValueError,TypeError,RecursionError) as e:
        raise Aviso(f"No pude verificar {nombre}. {str(e)[:120]}") from e

def _revisar(plan,nombre,arbol,previos):
    librerias={n[:-3]:funciones(ast.parse(s)) for n,s in previos.items() if n in ("logica.py","datos.py","consultas.py")}
    interfaz=nombre=="principal.py"
    pruebas=nombre=="pruebas.py"
    necesarias=set(librerias) if interfaz else {"logica"} if pruebas else set()
    utilizables=set(librerias) if interfaz or pruebas else set()
    alias={}
    simbolos={}
    usos=set()
    definidas=set()
    llamadas=[]
    for n in ast.walk(arbol):
        if isinstance(n,ast.ImportFrom) and n.level:raise Aviso("Usa importaciones directas por nombre de módulo.")
        if isinstance(n,(ast.Import,ast.ImportFrom)):
            for a in n.names:
                mod=(a.name if isinstance(n,ast.Import) else n.module).split(".")[0]
                if mod in sys.stdlib_module_names:continue
                if mod not in utilizables:raise Aviso(f"{nombre} depende de un módulo no disponible, {mod}.")
                if isinstance(n,ast.Import):alias[a.asname or mod]=mod
                else:
                    if a.name not in librerias[mod]:raise Aviso(f"{mod} no ofrece {a.name}. Usa las firmas indicadas.")
                    simbolos[a.asname or a.name]=(mod,a.name)
        if isinstance(n,ast.Call):
            llamadas.append(n)
    for n in arbol.body:
        if isinstance(n,(ast.FunctionDef,ast.ClassDef)):
            if n.name in definidas:raise Aviso("Definición duplicada de "+n.name)
            definidas.add(n.name)
        elif isinstance(n,(ast.Import,ast.ImportFrom)):continue
        elif isinstance(n,ast.Expr) and isinstance(n.value,ast.Constant) and isinstance(n.value.value,str):continue
        elif isinstance(n,(ast.Assign,ast.AnnAssign)) and not any(isinstance(a,ast.Call) for a in ast.walk(n)):continue
        elif (interfaz or pruebas) and isinstance(n,ast.If) and ast.unparse(n.test)=="__name__ == '__main__'":continue
        else:raise Aviso(f"Evita acciones al importar {nombre}. Coloca las llamadas dentro de funciones.")
    for n in llamadas:
        f=n.func
        if getattr(f,"id",getattr(f,"attr","")) in ("eval","exec","compile","__import__"):
            raise Aviso("El módulo intenta ejecutar texto como código. Usa solo datos y lectores de formato de la biblioteca estándar.")
        if getattr(f,"id",getattr(f,"attr","")) in ("open","read_text","write_text"):
            for k in n.keywords:
                if k.arg=="encoding" and isinstance(k.value,ast.Constant) and isinstance(k.value.value,str):
                    try:codecs.lookup(k.value.value)
                    except (LookupError,ValueError):raise Aviso("La codificación no existe. Usa utf-8.")
        if isinstance(f,ast.Attribute) and isinstance(f.value,ast.Name) and f.value.id in alias:
            mod,func=alias[f.value.id],f.attr
        elif isinstance(f,ast.Name) and f.id in simbolos:mod,func=simbolos[f.id]
        else:continue
        if func not in librerias[mod]:raise Aviso(f"{mod} no ofrece {func}. Usa las firmas indicadas.")
        if any(isinstance(a,ast.Starred) for a in n.args) or any(k.arg is None for k in n.keywords):
            raise Aviso("Usa argumentos explícitos en "+func+" para comprobar la llamada.")
        contrato=firma(librerias[mod][func])
        try:contrato.bind(*n.args,**{k.arg:k.value for k in n.keywords})
        except TypeError as e:raise Aviso(f"Llamada incorrecta a {mod}.{func}{contrato}. {e}") from e
        usos.add(mod)
    if necesarias-usos:raise Aviso("Faltan llamadas a funciones de "+", ".join(sorted(necesarias-usos))+".")
    if interfaz:
        if "main" not in funciones(arbol) or not any(isinstance(n,ast.If) and any(isinstance(c,ast.Call) and isinstance(c.func,ast.Name) and c.func.id=="main" for c in ast.walk(n)) for n in arbol.body):
            raise Aviso("Define main y llámala bajo la condición de entrada de Python.")
    elif pruebas:
        casos=[f for c in arbol.body if isinstance(c,ast.ClassDef) and any(ast.unparse(b) in ("TestCase","unittest.TestCase") for b in c.bases)
               for f in c.body if isinstance(f,ast.FunctionDef) and f.name.startswith("test_")]
        if len(casos)<2 or any(not any(isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr.startswith("assert") for n in ast.walk(f)) for f in casos):
            raise Aviso("Usa unittest.TestCase con dos métodos test_ distintos y aserciones.")
    else:
        if not funciones(arbol):raise Aviso("Faltan funciones públicas reutilizables en "+nombre)
        if nombre=="logica.py" and "datos.py" in dict(plan.archivos) and solicitados(plan.pedido):
            claves=solicitados(plan.pedido)
            if set(campos({"logica.py":ast.unparse(arbol)}))!=set(claves):
                raise Aviso("Devuelve directamente un diccionario con estos campos exactos "+repr(claves)+".")
        for f in funciones(arbol).values():
            if all(isinstance(s,ast.Pass) or isinstance(s,ast.Expr) and isinstance(s.value,ast.Constant) or isinstance(s,ast.Raise) and "NotImplementedError" in ast.unparse(s) for s in f.body):
                raise Aviso("La función "+f.name+" quedó vacía.")
        if any(isinstance(c.func,ast.Name) and c.func.id=="input" for c in llamadas):raise Aviso("Deja la entrada de teclado en principal.py.")
        if nombre!="datos.py" and any(getattr(c.func,"id",getattr(c.func,"attr","")) in ("open","read_text","write_text","read_bytes","write_bytes") for c in llamadas):
            raise Aviso("El acceso a archivos pertenece a datos.py. Usa solo valores y registros en memoria.")
        if SIN_EXPORTAR.search(simple(plan.pedido)) and any("export" in f for f in definidas):raise Aviso("Se pidió excluir la exportación.")

