"""Diálogo local. Las respuestas generadas nunca constituyen órdenes de escritorio."""
import json
import re
import subprocess
import time
import perfiles as prefs
from acciones import simple, Tarea, APPS, ALTO, MANDATO
from secuencias import ordenar, busqueda_concreta, etiqueta, REFERENCIA, NO_ACTUAR, GENERICA, LENGUAJES, tema_valido

MODELO=re.compile(r"(?:que modelo(?: (?:de )?(?:ia|ya|ella|inteligencia artificial|lenguaje|chat|local))? "
                  r"(?:eres|usas|utilizas|tienes|esta(?:s)? (?:usando|activo|cargado|seleccionado))|"
                  r"cual es (?:tu|el) modelo(?: (?:actual|local|activo|seleccionado|de ia|de lenguaje|que usas))?|"
                  r"con que modelo (?:trabajas|funcionas|estoy hablando)|que ia eres)(?: ahora| en este momento)?$")
RECLAMO=re.compile(r"(?:(?:no es (?:cierto|verdad)|mentira)[, .]+)?(?:tu )?no (?:lo )?(?:has hecho|hiciste|lo hiciste|abriste|buscaste)(?: nada)?")
# Solo se usa sobre prosa generada en turnos SIN despacho a Windows.
ACCION=re.compile(r"(?:^|[.!?;:,\n]\s*|\b(?:ahora|ya|tambien|finalmente|enseguida|inmediatamente|y|yo|te|lo)\s+)"
    r"(?:(?:te|lo|ya|ahora|estoy|voy|sigo|estare|acabo de|voy a|he) )*"
    r"(?:abri|abro|abrire|abriendo|abierto|busco|busque|buscare|buscando|buscado|navegando|navegue|"
    r"escribi|escribiendo|descargue|descargando|descargado|descargare|guarde|guardando|guardado|"
    r"ejecute|ejecutando|ejecutado|pulse|pulsando|hice clic|haciendo clic|inicie|iniciando|"
    r"cerre|cerrando|cargue|subi|envie|enviado|completado|termine la tarea|"
    r"(?:abrir|buscar|descargar|hacer clic|ejecutar|navegar))\b")
INFORME="Este turno fue solo de conversación. No envié ninguna acción al equipo."

def afirmacion(text):
    limpio=simple(re.sub(r"[~*_#]+","",text))
    if not limpio:return False
    for m in ACCION.finditer(limpio):
        if m.group().split()[-1] in {"abrir","buscar","descargar","ejecutar","navegar","clic"} and not re.search(
                r"(?:voy a|acabo de|hice|haciendo) ",m.group()):continue
        return True
    return bool(re.search(r"\b(?:ya (?:lo )?hice|(?:se abrio|se ha abierto|esta abierto|ya esta abierta) (?:el navegador|google|youtube|la calculadora)|tarea (?:completada|realizada))\b",limpio))

def identidad():
    clave=prefs.actual.modelo
    for origen in ("ps","ls"):
        try:
            fila=next((m for m in prefs.inventario(origen) if m.get("modelKey")==clave and
                       (origen!="ps" or m.get("identifier")==prefs.alias(clave))),None)
        except (ValueError, OSError, subprocess.SubprocessError):
            continue
        if fila:
            nombre=str(fila.get("displayName") or clave)[:150]
            q=fila.get("quantization") or {}
            if isinstance(q,dict) and q.get("name"):nombre+=" ("+str(q["name"])+")"
            estado="está cargado" if origen=="ps" else "está seleccionado"
            return f"Soy {prefs.actual.nombre}. El modelo de chat que {estado} en LM Studio es {nombre}. Whisper Small transcribe tu voz."
    return f"Soy {prefs.actual.nombre}. Tienes seleccionado {clave}. No pude comprobar qué modelo está cargado en LM Studio."

def contestar(text):
    t=simple(text)
    if MODELO.search(t):return identidad()
    if RECLAMO.fullmatch(t):
        return "No doy la tarea por hecha. Puedo verificar una nueva orden si me indicas qué abrir o buscar."
    return ""

VAGO=re.compile(r"(?:(?:pues |si )?(?:hazlo|haz eso|haz (?:lo mismo|lo de antes|algo|lo que te dije)|adelante|continua|termina|sigue|dale)|"
    r"tu sabes|ya sabes|lo de antes|lo mismo|eso|lo que sea|cualquier cosa|(?:hazlo )?como (?:tu )?quieras|tu decide|decide tu|no se|si|ok|vale|claro|ahi|eso mismo|algo|me da igual|cualquiera)")
PARAR="Me falta un dato concreto. Dejé la tarea en pausa sin enviar acciones. Puedes darme una nueva orden completa."
SIN_DATOS="¿Qué quieres hacer y en qué aplicación?"
DESTINOS={"google":"Google","youtube":"YouTube","imagenes":"Google Imágenes"}

def contexto(dato,nivel,modo):
    # La interfaz descarta este campo antes de enviar el siguiente turno.
    return json.dumps([prefs.actual.modelo,nivel,modo,time.monotonic(),dato],ensure_ascii=False)

def recuperar(request,nivel):
    try:
        modelo,permiso,modo,inicio,dato=json.loads(request.get("pending",""))
        if ((modelo,permiso,modo)==(prefs.actual.modelo,nivel,request["mode"]) and
            0<=time.monotonic()-inicio<180 and isinstance(dato,list) and len(dato)==2 and
            all(isinstance(x,str) and len(x)<=180 for x in dato)):
            return tuple(dato)
    except (ValueError,TypeError):pass
    return None

def falta(pregunta,tipo="orden",dato=""):
    return [Tarea("aclarar",pregunta)],(tipo,dato),""

def incompleto(t):
    return not t or VAGO.fullmatch(t) or GENERICA.fullmatch(t) or REFERENCIA.fullmatch(t)

def completar(previo,t):
    """Solo admitir datos literales. Un sí nunca completa un destino desconocido."""
    tipo,dato=previo
    if re.fullmatch(r"(?:no|nada|cancelar?|olvidalo|mejor no|dejalo|para|detente|alto|ya no|no gracias)",t):
        return [Tarea("aclarar","Cancelé la petición pendiente. No inicié ninguna acción.")],"",""
    site=re.fullmatch(r"(?:en )?(youtube|google)(?: por favor)?",t)
    ref=re.fullmatch(r"(?:(?:busca|buscar|busque|haz) )?(.+?) en (google|youtube)",t)
    elegido=site[1] if site else ref[2] if ref and REFERENCIA.fullmatch(ref[1]) else ""
    paso=None
    if tipo in ("guia","codigo") and tema_valido(t) and not (NO_ACTUAR.search(t) or MANDATO.match(t) or incompleto(t)):
        # Solo se completa un borrador de chat. Nunca se hereda abrir, guardar o ejecutar.
        if tipo=="guia" and re.fullmatch(r"(?:sobre |de )?[\w #+.-]{2,85}",t) and not re.search(
                r"\b(?:haz|prepara|como|por que|que|gracias|hola|mejor|quiero|modelo|entiendes|dime|puedes|ayuda|bueno)\b",t):
            tema=re.sub(r"^(?:sobre |de )","",t)
            if not incompleto(tema):return [Tarea("guia",tema)],"",""
        if tipo=="codigo" and dato in LENGUAJES.values() and re.match(r"^(?:(?:que|para) )?\w+(?:ar|er|ir|e|a) .+",t):
            if not re.search(r"\b(?:algo|cosas?|hola|puedes|tarea|lo que|compil\w*|ejecut\w*|subelo|cargalo|abre|busca|guarda|archivo|cualquiera)\b",t):
                return [Tarea("codigo",dato)],"",""
    if (tipo=="destino" or tipo=="verificado" and ref and REFERENCIA.fullmatch(ref[1])) and elegido and not incompleto(dato):
        paso=busqueda_concreta("busca "+dato,elegido)
        if paso and paso.destino!=elegido:paso=None
    elif tipo=="propuesta" and t in ("si","si hazlo","adelante","hazlo","pues hazlo","si por favor"):
        acciones=ordenar(dato)
        if len(acciones)==1 and acciones[0].ruta=="sitio":paso=acciones[0]
    elif tipo=="programa" and t in APPS:
        paso=Tarea("app",APPS[t])
    elif (tipo=="tema" or tipo=="propuesta" and dato=="abre youtube") and not (incompleto(t) or site or ALTO.search(t) or NO_ACTUAR.search(t)):
        if dato=="abre youtube":dato="youtube"
        if dato not in DESTINOS:return None
        # Una frase completa se procesa aparte como una orden nueva.
        literal=re.sub(r"^(?:busca(?:r|me)?|busque|puscar) ","",t)
        if (not MANDATO.match(literal) and not incompleto(literal) and
                not re.search(r"\b(?:como estas|hola|gracias|porque|por que|perdon|mejor|no quiero|quiero que|puedes|sabes|mis?|personal|otra cosa|en google|en youtube|modelo de ia|te dije)\b",literal)):
            paso=busqueda_concreta("busca "+literal,dato)
            if paso and (paso.destino!=dato or incompleto(paso.consulta)):paso=None
    if paso:
        return [paso],"",etiqueta(paso)
    return None

def resolver(text,request,nivel):
    t=simple(text).replace("you tube","youtube")
    previo=recuperar(request,nivel)
    # Las incidencias solo sirven para explicar. Nunca se convierten en órdenes.
    if previo and previo[0]=="buscar-detenido" and previo[1] in APPS.values():
        if re.fullmatch(r"(?:y )?(?:por que (?:te )?(?:detuviste|paraste|frenaste)|que (?:paso|ocurrio)|por que no (?:lo )?(?:abriste|hiciste))",t):
            nombre="Arduino IDE" if previo[1]=="arduino ide" else previo[1]
            mensaje=("El control de seguridad detuvo la escritura de «"+nombre+"» en Buscar de Windows. "
                     "No confirmé que se abriera el programa. No repetí la entrada.")
            return [Tarea("aclarar",mensaje)],"",""
    if (re.match(r"^(?:bus(?:ca|que)\w*|abre\w*|crea\w*|prepara\w*|haz\w*)\b",t)
            and re.search(r"[,;.! ]+(?:cancelalo|cancela|detente|olvidalo|mejor no|no lo hagas)$",t)):
        return [Tarea("aclarar","Petición cancelada. No inicié ninguna acción.")],"",""
    if (request["mode"]=="reply" and re.search(r"\barduino\b",t)
            and re.search(r"\b(?:codigo|programa|sketch)\b",t)
            and re.search(r"\b(?:2sp32|es now)\b",t) and not re.search(r"\besp(?:-| )?now\b",t)):
        if previo and previo[0]=="orden":return [Tarea("aclarar",PARAR)],"",""
        return falta("¿Querías comunicar dos ESP32 por ESP-NOW o usar otro protocolo? Dime la orden completa antes de preparar el código.")
    if re.fullmatch(r"(?:entonces[, ]+)?(?:has me|hazme|haz me|hazmelo)",t) or re.fullmatch(
            r"(?:(?:necesito|quiero|haz|hazme|crea|creame)\b.{0,50} )?lo que te pedi hace (?:un|unos|dos|tres|[0-9]+) minutos?(?: antes)?",t):
        return [Tarea("aclarar","No retomé la tarea. Indica el objetivo y el destino en una orden completa.")],"",""
    if previo:
        completo=completar(previo,t)
        if completo:return completo
    plan,pendiente,detalle=interpretar(text,t,request)
    if previo and previo[0]!="verificado" and (pendiente or incompleto(t)):
        return [Tarea("aclarar",PARAR)],("pausa",""),""
    return plan,pendiente,detalle

def interpretar(text,t,request):
    if re.search(r"\b(?:haz|haga|hacer|pon|usa|completa|termina|resuelve|arregla) (?:lo que (?:quieras|puedas|se te ocurra|te dije)|cualquier (?:otra )?cosa|algo|eso|todo)(?:$| en | con | y |,| para )",t):
        return falta("¿Qué resultado concreto necesitas y dónde?")
    if re.fullmatch(r"(?:haz\w*|prepara\w*|dame|crea\w*|quiero) (?:una? |la )?guia(?: (?:de|para|sobre) (?:eso|algo|lo mismo|lo que sea))?",t):
        return falta("¿De qué tema quieres la guía?","guia")
    if re.fullmatch(r"(?:busca|buscar|buscame) (?:en )?(?:internet|la web|el navegador|la red)",t):
        return falta("¿Qué tema quieres buscar y en qué sitio?")
    codigo=re.fullmatch(r"(?:haz\w*|escrib\w*|gener\w*|crea\w*|prepara\w*|dame) (?:un |una |el )?(?:programa|script|codigo|funcion|sketch) (?:en |de |para )?(python|java|arduino)(?: (?:sin compilar|sin ejecutar|sin cargarlo))?",t)
    if codigo:
        lenguaje=LENGUAJES[codigo[1]]
        return falta("¿Qué debe hacer el borrador de "+lenguaje+"?","codigo",lenguaje)
    if re.fullmatch(r"(?:dame|hazme|escribe|haz|crea) (?:algo de |un |el )?(?:codigo|programa|script|sketch)",t):
        return falta("¿En qué lenguaje y con qué función quieres el borrador?")
    if t in ("pues hazlo","hazlo","si hazlo","si adelante","adelante"):
        # Compatibilidad con clientes antiguos. Revalidar el mandato del usuario
        # y mostrar el plan para autorización nueva, incluso en modo completo.
        hist=request.get("history",[])
        if ("pending" not in request and len(hist)>=2 and hist[-2].get("role")=="user" and hist[-1].get("role")=="assistant"
                and simple(str(hist[-1].get("content",""))).startswith(("entendido","de acuerdo","voy a"))):
            previo=ordenar(str(hist[-2].get("content","")))
            if len(previo)>1 and all(p.ruta in ("sitio","app","cuenta") for p in previo):
                return previo,"","\n".join(map(etiqueta,previo))
        return [Tarea("aclarar","No tengo una tarea pendiente confirmada. Dime la orden completa para evitar repetir una acción.")],"",""
    if VAGO.fullmatch(t) and t not in ("si","ok","vale","claro","no se","continua","sigue","termina"):
        return falta(SIN_DATOS)
    if re.fullmatch(r"(?:abre|abrir|inicia) (?:(?:el |la |esa |ese |una? )?(?:otra? |otro )?(?:programa|aplicacion|app)|el otro|eso|lo anterior)",t):
        return falta("¿Qué programa quieres abrir?","programa")
    if re.fullmatch(r"(?:abre|edita|modifica|descarga|guarda|borra|ejecuta|envia) (?:(?:el |la |mi |un |una |este |ese |esa )(?:archivo|documento|carpeta)|lo de antes|aquello|lo que te dije|el primero|algo|eso|todo)",t):
        return falta("¿Qué elemento específico quieres usar y en qué aplicación?")
    if t in ("youtube","google"):
        return falta("¿Qué quieres hacer en "+DESTINOS[t]+"? Puedes pedir que lo abra o decirme qué buscar.","tema",t)
    if REFERENCIA.fullmatch(t):return falta(SIN_DATOS)
    if re.match(r"^busca\w* ",t) and re.search(r"\bmis? (?:archivos?|fotos|documentos|correo|carpetas?)\b",t) and re.search(r"\b(?:google|youtube)\b",t):
        return falta("Indica un tema público para buscar en internet o un archivo para revisar en tu equipo.")
    if NO_ACTUAR.search(t):
        return ordenar(text),"",""
    if request["mode"]=="reply" and re.fullmatch(r"mabre[, ]+youtube",t):
        return falta("¿Quieres abrir YouTube?","propuesta","abre youtube")
    corta=re.fullmatch(r"(?:videos?|tutoriales?|fotos?|imagenes) de (.+) en (google|youtube)",t)
    if corta and not incompleto(corta[1]) and not ALTO.search(t):
        paso=busqueda_concreta("busca "+t)
        if paso and not incompleto(paso.consulta):
            return falta("¿Quieres "+etiqueta(paso)[0].lower()+etiqueta(paso)[1:]+"?","propuesta","busca "+t)
    m=re.fullmatch(r"(?:busca(?:r|me)?|busque|puscar)(?: (.+))?",t)
    if m and ("puscar" not in t or request["mode"]=="reply"):
        resto=m[1] or ""
        sitio=re.search(r"(?:^| )en (google|youtube)(?: |$)",resto)
        if sitio and incompleto((resto[:sitio.start()]+" "+resto[sitio.end():]).strip()):
            return falta("¿Qué tema quieres buscar en "+DESTINOS[sitio[1]]+"?","tema",sitio[1])
        if incompleto(resto):return falta("¿Qué tema y qué sitio quieres usar para la búsqueda?")
    plan=ordenar(text)
    if len(plan)==1 and plan[0].ruta=="chat" and m and m[1]:
        paso=busqueda_concreta("busca "+m[1],"google")
        if paso and paso.destino=="google" and not incompleto(paso.consulta):
            return falta(f"¿Busco «{paso.consulta}» en YouTube o en Google?","destino",paso.consulta)
    if plan[0].ruta=="aclarar":return falta(plan[0].destino)
    return plan,"",""
