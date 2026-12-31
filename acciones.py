"""Clasificación de la petición actual y política de interacción de Lumbre."""
import re
import unicodedata
from dataclasses import dataclass
from urllib.parse import urlencode
from local import Aviso

SITIOS = {
    "youtube":"https://www.youtube.com/","google":"https://www.google.com/",
    "gmail":"https://mail.google.com/","google maps":"https://maps.google.com/",
    "wikipedia":"https://es.wikipedia.org/","whatsapp web":"https://web.whatsapp.com/",
    "github":"https://github.com/","google drive":"https://drive.google.com/",
}
APPS = {name:name for name in ("calculadora","bloc de notas","paint","explorador de archivos",
        "arduino ide","chrome","edge","firefox","visual studio code")}
APPS.update({"notepad":"bloc de notas","google chrome":"chrome","microsoft edge":"edge",
             "arduino":"arduino ide","ide de arduino":"arduino ide","vs code":"visual studio code"})
NIVELES = ("ask","auto","full")
INFO = ("Puedo hacer guías, buscar en Google y YouTube, preparar código para Arduino, Python y Java, abrir aplicaciones, leer la pantalla y usar el ratón y el teclado "
        "para realizar tareas. También puedo editar documentos visibles y descargar archivos. "
        "Las acciones dependen del permiso que elijas en la barra lateral.")
VERBOS = (
    r"abre(?:me)?|abrir|inicia|iniciar|lanza|ejecuta|entra (?:a|en)|ve a|navega a|"
    r"(?:haz|hacer|hacerle|dar|darle|dale|da) (?:un )?(?:doble )?click?|"
    r"mueve(?:me)?|mover|desplaza|desplazate|baja|sube|arrastra|"
    r"presiona|presionar|pulsa|pulsar|teclea|escribe|escribir|escribele|pega|copia|selecciona|marca|"
    r"edita|editar|corrige|guarda|guardar|cierra|minimiza|maximiza|"
    r"busca|buscar|reproduce|pon|descarga(?:me)?|descargar|renombra|elimina|borra|"
    r"lee|leer|mira|revisa|describe|clic[k]?|doble clic[k]?|crea|rellena|cambia")
MANDATO = re.compile(r"^("+VERBOS+r")\b\s*(.*)$")
CONTEXTO = re.compile(r"\b(?:pantalla|ventana|navegador|pestana|youtube|google|carpeta|archivo|editor|"
    r"documento|pantalla|aplicacion|programa|escritorio|fichero|raton|mouse|cursor|teclado|"
    r"boton|texto seleccionado|seleccion actual|hoja de calculo|excel|word|bloc de notas|"
    r"notepad|calculadora|enlace|icono|portapapeles|monitor|cuadro de texto|explorador|pagina|"
    r"spotify|discord|chrome|edge|firefox|barra de tareas|barra de direcciones|nueva nota|campo|"
    r"cuadro de busqueda|menu inicio|control|ctrl|tecla)\b|\.\w{2,6}\b")
ALTO = re.compile(r"\b(?:contrasena|credenciales|pag[ao]|pag[au]r|compra\w*|transfiere|transferencia|"
    r"envia\w*|publica\w*|inicia sesion|firmar|firma|desinstala\w*|instala\w*|formatea\w*|"
    r"elimina\w*|borra\w*|sobrescribe\w*|vaciar|permisos|administrador|terminal|cmd|powershell|"
    r"registro de windows|desactiva\w*|comparte\w*|privado|tarjeta|banc[oa]|ejecuta\w*)\b")
CAMBIOS = re.compile(r"\b(?:guard\w*|edit\w*|renombra\w*|modifica\w*|reemplaza\w*|cierra|"
    r"adjunta\w*|descarga\w*|mueve el archivo|elimina\w*)\b")


@dataclass(frozen=True)
class Tarea:
    ruta:str
    destino:str=""
    consulta:str=""


def simple(t):
    return " ".join("".join(c for c in unicodedata.normalize("NFKD", t.casefold())
                            if not unicodedata.combining(c)).split()).strip(" ¡!¿?.,:;")


def lectura_local(texto):
    t=re.sub(r"^(?:(?:oye|lumbre|por favor|ahora|porfa)[, ]+)+","",simple(texto))
    if re.fullmatch(r"que (?:aplicacion|ventana) (?:esta activa|tengo (?:abierta|al frente)|esta al frente)(?: ahora)?",t):return "titulo"
    if re.fullmatch(r"(?:lee (?:el )?texto (?:visible|de la ventana(?: activa)?)|que dice (?:en )?(?:mi |la |esta )?(?:pantalla|ventana|pagina)(?: ahora)?)",t):return "texto"
    return ""

# La búsqueda usa únicamente el tema de una orden explícita del turno actual.
# La URL se escribe solo tras localizar la barra nativa en una pestaña nueva.
BUSCAR = r"(?:busca(?:me|r(?:me)?|lo|la|los|las)?|busque(?:s|me|lo|la|los|las)?|encuentra(?:me)?)"
FOTO = r"(?:fotos?|fotografias?|imagenes|imagen)"
GOOGLE = r"(?:en |por )google(?: imagenes| images)?"
OTRO_DESTINO = re.compile(r"\b(?:drive|maps|youtube|gmail|whatsapp|instagram|facebook|bing|wikipedia|"
    r"mis? (?:fotos|documentos|archivos|equipo|pc|computadora|escritorio|carpetas?|galeria|correo)|"
    r"carpeta|archivo|explorador|en (?:la |mi |esta )?(?:ventana|pantalla)|esta pagina|este documento|"
    r"portapapeles|disco duro|google fotos(?! de ))\b")


def busqueda(t, original):
    """Reconoce búsquedas simples. Las tareas de varios pasos conservan su controlador."""
    orden=re.sub(r"^abre google(?: imagenes)?(?:,? y | para |, )", "", t)
    m=re.match(r"^("+BUSCAR+r")\b[ ,:]*", orden)
    if not m and not re.search(r"[.!,?]\s*"+BUSCAR+r"\b", orden):
        return None
    fotos=bool(re.search(r"\b"+FOTO+r"\b|google images\b", t))
    if not fotos and not re.search(r"\bgoogle\b", t):
        return None
    if re.search(r"\b(?:no|nunca|sin buscar|sin internet|sin abrir|solo simula|ejemplo de|si te digo)\b",t):
        return Tarea("chat")
    if re.search(r"\b(?:publica\w*|envi\w*|compart\w*|subir|sube)\b", t):
        return Tarea("aclarar", "Entendí una búsqueda y también una posible petición de compartir. "
                     "No publiqué ni envié nada. Si solo quieres ver resultados, dime «Busca una foto de…» y el tema.")
    if not m:
        return Tarea("aclarar", "¿Qué tema quieres buscar? Dime «Busca en Google» seguido del tema.")
    if OTRO_DESTINO.search(t):
        return None
    if ALTO.search(t) or re.search(r"[@\\\r\n]|\b(?:token|clave|personal|confidencial|privad\w*|"
                                 r"mi|mis|este archivo|este chat|del historial|lo que dije)\b",original,re.I):
        return Tarea("aclarar","Para buscar en internet, indica solo el tema público que quieras consultar.")
    if re.search(r"\b(?:luego|despues|y (?:haz|abre|selecciona|busca|pulsa|escribe|copia|entra|ve)\w*|"
                 r"descarg\w*|guard\w*|click?|con el (?:raton|mouse|teclado))\b", orden):
        return Tarea("screen")
    # Admite una repetición oral del destino o del tipo de resultado, sin enviar
    # la segunda oración al buscador ni tomar temas del historial.
    partes=re.split(r"[.!?;]+\s+|,\s+(?=(?:"+BUSCAR+r"|quiero|necesito)\b)",orden[m.end():])
    for otra in partes[1:]:
        if not re.fullmatch(r"(?:"+BUSCAR+r" "+GOOGLE+r"|(?:quiero|necesito) (?:una? )?"+FOTO+
                            r"(?: de (?:esa|ese|la misma|el mismo) [\w-]+)?)",otra):
            return Tarea("aclarar","Dime solo qué quieres buscar en Google, en una frase.")
    tema=re.sub(r"^"+GOOGLE+r"\b[ ,:]*","",partes[0])
    tema=re.sub(r"[, ]+"+GOOGLE+r"$","",tema)
    tema=re.sub(r"^(?:(?:una|unas|las|la|algunas) )?"+FOTO+r"\b[ ,:]*","",tema)
    tema=re.sub(r"^"+GOOGLE+r"\b[ ,:]*","",tema).strip(" ,:")
    if fotos:
        tema=re.sub(r"^(?:del? |a (?:la |el )?)","",tema)
    if (not tema or len(tema)>300 or not re.search(r"\w",tema) or
            re.fullmatch(r"(?:eso|esto|esa|ese|ella|el|lo anterior|de|del|de eso|de ella|de el|(?:de )?esa \w+)",tema)):
        return Tarea("aclarar","¿Qué quieres buscar? Dime el tema junto con la orden de búsqueda.")
    # Recupera mayúsculas, acentos y símbolos del dictado o del texto tecleado.
    limpio=" ".join(unicodedata.normalize("NFC",original).split()).strip(" ¡!¿?.,:;")
    pos=simple(limpio).find(tema)
    if pos>=0 and simple(limpio[pos:pos+len(tema)])==tema:
        tema=limpio[pos:pos+len(tema)]
    return Tarea("sitio","imagenes" if fotos else "google",tema)


def clasificar(texto):
    t=simple(texto)
    if not t or re.search(r"\b(?:que (?:tareas |cosas )?puedes hacer|que sabes hacer|cuales son tus (?:funciones|permisos)|"
            r"tienes (?:acceso|permiso)|eres capaz de|que funciones tienes|que puedes controlar)\b",t):
        return Tarea("info")
    t=re.sub(r"^(?:(?:oye|lumbre|por favor|ahora|porfa)[, ]+)+","",t)
    t=re.sub(r"[, ]+(?:por favor|porfa)$","",t)
    if re.match(r"^(?:no|nunca|dime|explicame|como|si |cuando |por que|que pasa|imagina|supongamos|es posible|sabes)\b",t):
        return Tarea("chat")
    if re.search(r"\b(?:sin (?:ejecutar|actuar|hacer clic)|no (?:lo )?(?:hagas|ejecutes|abras|toques)|"
                 r"solo (?:dime|explica|simula)|a modo de ejemplo|hipoteticamente)\b",t):
        return Tarea("chat")
    if lectura_local(t):return Tarea("lectura")
    if re.fullmatch(r"(?:que (?:ves|hay|dice)|que aparece) (?:en )?(?:mi |la |esta )?(?:pantalla|ventana|pagina)(?: ahora)?",t):
        return Tarea("lectura")
    t=re.sub(r"^(?:(?:puedes|podrias|quiero que|te pido que|me puedes|me podrias|necesito que|por favor)[, ]+)+","",t)
    t,con_entrada=re.subn(r"^(?:usa|usar|utiliza|utilizar) (?:el )?(?:mouse|raton|teclado) para ","",t)
    if re.fullmatch(r"(?:usar|controlar|manejar) (?:mi |el |la )?(?:computador|computadora|raton|mouse|teclado|pc)(?: y (?:el )?(?:teclado|mouse|raton))?",t):
        return Tarea("info")
    t=re.sub(r"^abras\b","abre",t)
    t=re.sub(r"^hagas\b","haz",t)
    web=busqueda(t,texto)
    if web is not None:
        if con_entrada and web.ruta=="sitio":return Tarea("screen")
        return web
    m=MANDATO.match(t)
    if not m:return Tarea("chat")
    v,rest=m.groups()
    if not rest:return Tarea("chat")
    target=re.sub(r"^(?:el |la |mi |la aplicacion |el sitio )+","",rest)
    target=target.replace("you tube","youtube")
    if v in ("abre","abreme","abrir","entra a","entra en","ve a","inicia","iniciar","lanza","navega a"):
        if target in SITIOS:return Tarea("sitio",target)
        if target in APPS:return Tarea("app",APPS[target])
    if v.startswith("descarg") and re.search(r"\b(?:visibles?|enlaces?|partes?|archivos?|excel|pdfs?|hojas?|xlsx|csv|zip|rar)\b",rest):
        return Tarea("files")
    if v in ("lee","leer","mira","revisa","describe") and CONTEXTO.search(rest):
        if not re.search(r"\b(?:y|luego|despues|entonces)\b",rest):return Tarea("lectura")
    if v in ("abre","abreme","abrir","lanza","minimiza","maximiza","navega a","desplazate","pulsa","pulsar","presiona","presionar","teclea","arrastra") or "clic" in v:
        return Tarea("screen")
    if v in ("escribe","escribir","crea","corrige","describe","revisa","lee","escribele","cambia","edita","editar"):
        if re.search(r"\b(?:codigo|funcion|poema|cuento|resumen|cancion|guion|correo|ejemplo|historia|traduccion|explicacion|receta|mensaje|tutorial)\b",rest) and not re.search(r"\b(?:en|del?) (?:el |la |mi )?(?:editor|documento|bloc de notas|archivo|word|excel|ventana|pantalla)\b",rest):
            return Tarea("chat")
    if CONTEXTO.search(rest):return Tarea("screen")
    return Tarea("chat")


def confirmar(nivel,ruta,texto):
    t=simple(texto)
    if nivel not in NIVELES or nivel=="ask":return True
    if ALTO.search(t):return True
    if nivel=="auto" and (ruta=="files" or CAMBIOS.search(t) or
        (ruta=="screen" and re.search(r"\b(?:escrib\w*|pega\w*|teclea\w*)\b",t) and
         re.search(r"\b(?:archivo|documento|editor|hoja|excel|word|bloc de notas)\b|\.\w{2,6}\b",t)) or
        (ruta=="screen" and re.search(r"\b(?:internet|https?|web|busca\w*|busque\w*|encuentra\w*|navega|correo|login)\b",t))):
        return True
    return False


def direccion(tarea):
    if tarea.ruta!="sitio":raise Aviso("Falta el sitio solicitado.")
    if not tarea.consulta and tarea.destino in SITIOS:return SITIOS[tarea.destino]
    if tarea.consulta and tarea.destino=="youtube":
        return SITIOS["youtube"]+"results?"+urlencode({"search_query":tarea.consulta})
    if tarea.consulta and tarea.destino in ("google","imagenes"):
        parametros={"q":tarea.consulta}
        if tarea.destino=="imagenes":parametros["udm"]="2"
        return SITIOS["google"]+"search?"+urlencode(parametros)
    raise Aviso("No reconocí el buscador solicitado.")
