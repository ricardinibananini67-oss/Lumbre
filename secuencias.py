"""Encargos compuestos. El modelo redacta contenido, nunca elige acciones ni permisos."""
import re
import ast
import perfiles as prefs
from acciones import Tarea, clasificar, simple, direccion, ALTO
from local import Aviso, modelo, preguntar

REDACTAR={"codigo","guia"}
VISIBLES={"app","sitio","borrador","cuenta"}
LIMITES=re.compile(r"\b(?:sin (?:compilar|ejecutar|subir|cargar)|(?:pero )?no (?:lo )?(?:compil\w*|ejecut\w*|sub\w*|carg\w*))\b.*$")
CODIGO=re.compile(r"\b(?:codigo|sketch|programa|programar|progr[aá]ma(?:me)?|script|funcion|ejemplo)\b")
LENGUAJES={"arduino":"Arduino","java":"Java","python":"Python"}
MANDATO=r"(?:abre(?:me)?|abrir|inicia|iniciar|busca(?:me|r|rme)?|busque(?:me|s)?|encuentra(?:me)?)"
CUENTA=re.compile(r"(?:haz(?:me)?|hace|hacer|realiza|calcula) (?:una? )?(?:cuenta|calculo|operacion|suma) "
                  r"(?:aleatori[ao]|al azar) (?:en|con|usando) (?:la |mi )?calculadora(?: de (?:mi |la )?(?:computadora|pc))?")
CONECTOR=r"(?:luego|despues(?: de (?:esa tarea|eso))?|a continuacion|por ultimo|finalmente|al final(?: de (?:todas )?(?:esas acciones|eso))?)"
VERBO_PASO=r"(?:"+MANDATO+r"|haz(?:me)?|hacer|realiza|calcula|cierra|escribe|descarga\w*|envia\w*|pulsa|presiona|selecciona|guarda\w*|elimina\w*|copia|borra\w*|entra|pon|reproduce|abrelo|crea)"
DIVIDIR=re.compile(r"(?:[,.;!? ]+(?:y )?"+CONECTOR+r"[, ]+|(?:[,.;!?] +(?:y )?|,? y )(?="+VERBO_PASO+r"\b))")
GUIA=re.compile(r"^(?:(?:haz\w*|crea\w*|prepara\w*|dame|escribe\w*|ayudame a crear|quiero) (?:una |la )?)guia (?:para aprender(?: a)?|sobre|de) (.+)$")
GENERICA=re.compile(r"(?:algo|alguna cosa|cualquier cosa|algo (?:bueno|interesante)|lo que sea|eso|esto|aquello|esa cosa|"
                    r"(?:un |una |unos |unas |el |la |los |las )?(?:videos?|tutoriales?|fotos?|imagenes|imagen|tema|receta|resultados?|ejemplos?)(?: de)?|"
                    r"lo (?:mismo|anterior|de antes)|(?:el |del |sobre el |de |de la )?(?:mismo tema|eso|esto)|"
                    r"en (?:google|youtube)|ahi|alli|en esa pagina|otra cosa|(?:eso |aquello |lo )?que te (?:dije|pedi|comente)(?: antes)?|"
                    r"lo que (?:quieras|veas|consideres|creas conveniente)|(?:el |la )?(?:primero|primera|otro|otra))")
NO_ACTUAR=re.compile(r"\b(?:no|nunca|sin (?:abrir|buscar|internet|actuar|ejecutar|hacerlo|hacer nada)|simula\w*|ejemplo de|si te|explica\w*|cancela\w*|olvidalo|detente|solo dime|hipoteticamente)\b")
ABRIR_WEB=re.compile(r"(?:abre(?:me)?|abrir|haz abre|entra a|entra en) (?:una? |la |otra )?(?:nueva )?(?:pestana (?:nueva )?(?:de |en )?)?(google(?: imagenes)?|youtube)(?: en (?:google(?: chrome)?|chrome|el navegador))?")
CORRECCION=re.compile(r"(?:[,.!?;] +| +)(?:perdon|quise decir|me referia a|corrijo|mejor(?=[, ]+(?:busca|busque)))\b[, :]+|[,.!?;] +mejor[, ]+")
PREGUNTAR="No pude separar todos los pasos con seguridad. No ejecuté ninguno. Indica qué quieres hacer en cada aplicación."

def busqueda_concreta(p, sitio=""):
    """Una consulta pública con destino explícito o indicado en la misma secuencia."""
    p=re.sub(r" en (?:esa|la|esta) (?:pestana|pagina)$","",p) if sitio else p
    m=re.fullmatch(r"(?:busca(?:me|r|rme)?|busque(?:me|s)?|encuentra(?:me)?) (.+)",p)
    if not m:return None
    tema=m[1]
    lugar=re.match(r"en (youtube|google(?: imagenes)?) (.+)",tema)
    fin=re.fullmatch(r"(.+?) en (youtube|google(?: imagenes)?)",tema)
    if lugar:sitio,tema=lugar.groups()
    elif fin:tema,sitio=fin.groups()
    foto=re.match(r"(?:(?:una?|unas|las|la|algunas) )?(?:imagenes|imagen|fotos?|fotografias?) (?:de |sobre )?(.+)",tema)
    if foto and sitio in ("","google","google imagenes"):
        sitio="imagenes"
        tema=foto[1]
    if sitio=="google imagenes":sitio="imagenes"
    if sitio=="youtube":
        tema=re.sub(r"^(?:(?:un|unos|los) )?videos? (?:de |sobre |para )?","",tema)
    tema=re.sub(r"^(?:un |unos )?tutorial(?:es)? (?:de |sobre |para aprender )","tutorial ",tema)
    if sitio not in ("youtube","google","imagenes") or not tema_valido(tema):return None
    if re.search(r"[.!?;]\s|\b(?:youtube|google|privado|personal|confidencial|contrasena|token|del historial|pestana|en esa pagina)\b|(?:, | y | para )"+VERBO_PASO+r"\b",tema):
        return None
    return Tarea("sitio",sitio,tema)

def expandir(t):
    # Solo completar verbos y destinos cuando el usuario sí indica ambos.
    t=re.sub(r"^busca (?:primero )?en (google|youtube) y (?:luego |despues )?en (google|youtube) (.+)$",
             r"busca en \1 \3 y busca en \2 \3",t) if not re.search(r"\b(?:abre|haz|busca) ",t[6:]) else t
    t=re.sub(r"^busca en (google|youtube) (.+?) y en (youtube|google) tambien$",r"busca en \1 \2 y busca lo mismo en \3",t)
    t=re.sub(r"((?:abre|busca) (?:un )?tutorial(?:es)? en (?:youtube|google)) y (?:otro|un tutorial) en (google|youtube)(?=$|[,.])",r"\1 y en \2",t)
    t=re.sub(r"(?: y |, )(?=(?:videos?|imagenes|fotos?|eso|lo mismo) (?:de |del |sobre |en ))"," y busca ",t)
    t=re.sub(r"[,.;] en (?:otra|una nueva) pestana[,]? (?=busca\b)"," y luego ",t)
    return t

def busquedas(parte,tema,sitio):
    """Resolver el tema solo a partir de un paso explícito de la misma petición."""
    if re.match(r"^(?:imagenes|fotos?|videos?|eso|lo mismo|el mismo tema|otro tutorial)\b",parte):
        parte="busca "+parte
    if tema and re.fullmatch(r"(?:abre|busca) (?:un |unos )?tutorial(?:es)? en (?:youtube|google)(?: y (?:en )?(?:youtube|google))?",parte):
        parte=re.sub(r"^(?:abre|busca) (?:un |unos )?tutorial(?:es)? en ",lambda _:"busca tutorial "+tema+" en ",parte)
    if tema and re.fullmatch(r"(?:otro|un tutorial|otro tutorial) en (?:google|youtube)",parte):
        parte="busca tutorial "+tema+" en "+parte.split()[-1]
    if tema:
        parte=re.sub(r"^haz lo mismo (?:pero )?con (.+)$",r"busca \1",parte)
        parte=re.sub(r"^haz lo mismo en ","busca lo mismo en ",parte)
        parte=re.sub(r"^busca (fotos?|imagenes|videos?) (?:de eso|sobre eso|de lo mismo|del mismo tema)(?= en (?:google|youtube)$|$)",
                     lambda m:"busca "+m[1]+" de "+tema,parte)
        if sitio and parte in ("busca eso","busca lo mismo","busca el mismo tema"):parte="busca "+tema
        parte=re.sub(r"^busca (?:videos? (?:de |sobre )?)?(?:lo mismo|eso|del mismo tema|el mismo tema|sobre el mismo tema)(?= en (?:google|youtube)$)",
                     lambda m:"busca "+tema,parte)
        parte=re.sub(r"^busca (?:un )?tutorial(?:es)? (?:de eso|del mismo tema|sobre el mismo tema)(?= en (?:google|youtube)$)",
                     lambda m:"busca tutorial "+tema,parte)
    ambos=re.fullmatch(r"(busca .+?) en (google|youtube) y (?:en )?(google|youtube)",parte)
    consultas=[ambos[1]+" en "+d for d in ambos.groups()[1:]] if ambos else [parte]
    salida=[]
    for fragmento in consultas:
        paso=busqueda_concreta(fragmento,sitio)
        if not paso or GENERICA.fullmatch(paso.consulta):return []
        salida.append(paso)
    return salida

def compuesta(t):
    """Interpretar todos los pasos o pedir aclaración antes de enviar la primera entrada."""
    guia=GUIA.fullmatch(t)
    if NO_ACTUAR.search(t) or not (guia or re.match(r"^(?:"+VERBO_PASO+r")\b",t)):return None
    if CUENTA.fullmatch(t):return [Tarea("cuenta","calculadora","aleatoria")]
    partes=[p.strip(" ,.") for p in DIVIDIR.split(expandir(t)) if p.strip(" ,.")]
    if len(partes)<2 and not re.fullmatch(r"busca .+ en (?:google|youtube) y (?:en )?(?:youtube|google)",t):return None
    if ALTO.search(t):
        if re.search(r"\b(?:google|youtube|calculadora)\b",t):return [Tarea("aclarar",PREGUNTAR)]
        return None
    if len(partes)>12:return [Tarea("aclarar",PREGUNTAR)]
    pasos=[]
    tema=""
    for parte in partes:
        if guia and not pasos:
            g=GUIA.fullmatch(parte)
            if not g or not tema_valido(g[1]) or GENERICA.fullmatch(g[1]):return [Tarea("aclarar",PREGUNTAR)]
            tema=g[1]
            pasos.append(Tarea("guia",tema))
            continue
        sitio=ABRIR_WEB.fullmatch(parte)
        if sitio:
            paso=Tarea("sitio",sitio[1])
        elif CUENTA.fullmatch(parte):
            paso=Tarea("cuenta","calculadora","aleatoria")
        else:
            anterior=pasos[-1] if pasos and pasos[-1].ruta=="sitio" else None
            heredado=anterior.destino if anterior else ""
            if anterior and anterior.consulta and re.match(r"^(?:busca\w* )?(?:una? )?(?:fotografias?|fotos?|imagenes|imagen) ",parte):
                heredado=""
            consultas=busquedas(parte,tema,heredado)
            if consultas:
                if anterior and not anterior.consulta and (consultas[0].destino==anterior.destino
                        or consultas[0].destino=="imagenes" and anterior.destino in ("google","google imagenes")):
                    pasos.pop()
                for consulta in consultas:
                    if consulta not in pasos:pasos.append(consulta)
                tema=consultas[-1].consulta.removeprefix("tutorial ")
                continue
            paso=clasificar(parte)
            if paso.ruta!="app":
                if guia or re.search(r"\b(?:youtube|google|calculadora)\b",t):
                    return [Tarea("aclarar",PREGUNTAR)]
                return None
        if paso not in pasos:pasos.append(paso)
    if len(pasos)>6 or any(p.destino=="google imagenes" for p in pasos):
        return [Tarea("aclarar",PREGUNTAR)]
    return pasos

def corregida(t):
    partes=CORRECCION.split(t)
    if len(partes)<2 or not re.match(r"^"+MANDATO+r"\b",t):return None
    inicio=partes[0].strip(" ,.")
    sitio=re.search(r"\b(youtube|google(?: imagenes)?)\b",inicio)
    if not sitio or not re.search(r"\bbus(?:ca|que)\w*\b",inicio):return None
    if ALTO.search(t) or NO_ACTUAR.search(t) or re.search(r"\b(?:despues|luego|al final)\b",t):
        return [Tarea("aclarar",PREGUNTAR)]
    # Una rectificación puede cambiar solo el sitio o solo el tema. No ejecutar
    # los fragmentos intermedios ni convertir conectores en términos de búsqueda.
    destino=sitio[1]
    paso=busqueda_concreta(inicio,destino)
    for parte in partes[1:]:
        orden=re.sub(r"^(?:(?:perdon|quise decir|me referia a|corrijo)[, :]+|mejor[, ]+(?=en |busca|busque))+","",parte.strip(" ,."))
        solo=re.fullmatch(r"(?:en )?(youtube|google(?: imagenes)?)",orden)
        if solo:
            destino=solo[1]
            if paso:paso=busqueda_concreta("busca "+paso.consulta,destino)
            continue
        if (not orden or re.fullmatch(r"(?:mejor|perdon|corrijo|quise decir|en|eso|lo mismo|ahi)",orden)
                or re.search(r"(?:[,;.] | y )"+VERBO_PASO+r"\b",orden)):
            paso=None
            break
        if not re.match(r"^"+MANDATO+r"\b",orden):orden="busca "+orden
        paso=busqueda_concreta(orden,destino)
        if not paso:break
        destino=paso.destino
    return [paso or Tarea("aclarar","¿Qué término definitivo quieres buscar y en qué sitio?")]

def tema_valido(tema):
    return (bool(tema) and len(tema)<180 and not ALTO.search(tema) and
            not re.search(r"[@:\\/;\n]|\b(?:mi|mis|privad\w*|no|clave|correo|cuenta|documento|pantalla|"
                          r"archivos?|carpeta|historial|luego|despues|descarga\w*|guarda\w*)\b",tema))

REFERENCIA=re.compile(r"(?:(?:la|el|esa|ese|esta|este) (?:receta|video|tutorial|tema|imagen|foto|anterior)|eso|esto|lo mismo|lo anterior)")

def ordenar(texto):
    pasos=_ordenar(texto)
    if any(p.ruta=="sitio" and p.consulta and (REFERENCIA.fullmatch(simple(p.consulta)) or GENERICA.fullmatch(simple(p.consulta))) for p in pasos):
        return [Tarea("aclarar","¿Qué tema quieres buscar? Necesito el tema concreto antes de abrir el navegador.")]
    if any(p.ruta=="sitio" and p.consulta and re.search(r"\b(?:en (?:youtube|google)|despues|luego|pestana)\b",simple(p.consulta)) for p in pasos):
        return [Tarea("aclarar",PREGUNTAR)]
    return pasos

def peticion_natural(t):
    """Variantes que mantienen el destino explícito y el alcance del pedido."""
    if NO_ACTUAR.search(t) or ALTO.search(t):return t
    t=re.sub(r"^primero[, ]+(?="+MANDATO+r"\b)","",t)
    t=re.sub(r"^(?:quisiera|me gustaria|quiero) que (?:me )?(?:buscaras|busques) ","busca ",t)
    t=re.sub(r"^en (youtube|google)[, ]+busca(?:me)? (.+?)(?=[.;,] | y luego |$)",r"busca en \1 \2",t)
    t=re.sub(r"^(?:ensename|muestrame) (?=(?:fotos?|imagenes|videos?) (?:de|sobre) )","busca ",t)
    t=re.sub(r"^ponme (?=videos de .+ en youtube$)","busca ",t)
    aprende=re.fullmatch(r"quiero aprender (?:a )?([^.,;!?]{2,90})[.,;] (?:hazme|dame|prepara(?:me)?) una guia(.*)",t)
    if aprende and tema_valido(aprende[1]) and not re.search(r"\b(?:y|luego|despues)\b",aprende[1]):
        t="hazme una guia de "+aprende[1]+aprende[2]
    return t

def _ordenar(texto):
    nombre=simple(prefs.actual.nombre)
    if nombre!="lumbre" and nombre not in {"no","nunca","sin","solo","dime","como","si","cuando","explica","simula"}:
        texto=re.sub(r"^"+re.escape(prefs.actual.nombre)+r"\s*[,!:]\s*","",texto,flags=re.I)
    # Solo se retiran saludos completos antes de una orden explícita. Un ejemplo
    # citado, una negación o una condición deben conservarse.
    texto=re.sub(r"^(?:(?:te lo perdono|está bien|esta bien|gracias|hola|bien|bueno|vale|ok(?:ey)?|va|claro|perfecto|entendido|de acuerdo|oye|lumbre)[.,! ]+)+(?=(?:abre|busca\w*|busque\w*|busqu[eé]|haz|por favor|puedes|quiero que|podrías)\b)","",texto.strip(),flags=re.I)
    base=clasificar(texto)
    t=simple(texto).replace("you tube","youtube")
    t=re.sub(r"[, ]+y[, ]+a la vez[, ]+"," y ",t)
    t=re.sub(r"^(abre (?:google|youtube)), (?:y )?busca",r"\1 y busca",t)
    t=re.sub(r"^(?:(?:oye|lumbre|por favor|ahora|porfa|puedes|podrias|me puedes|me podrias|quiero que|necesito que)[, ]+)+","",t)
    t=re.sub(r"[, ]+(?:por favor|porfa)$","",t)
    natural=peticion_natural(t)
    if natural!=t:
        t=natural
        base=clasificar(t)
    guia_inicial=GUIA.fullmatch(t)
    if guia_inicial and GENERICA.fullmatch(guia_inicial[1]):
        return [Tarea("aclarar","¿Sobre qué tema concreto quieres la guía?")]
    t=re.sub(r"^(?:me )?(?:abres|abras) (?=youtube\b|google\b)","abre ",t)
    t=re.sub(r"^(abre (?:youtube|google)(?: en google(?: chrome)?)? y )buscas ",r"\1busca ",t)
    t=re.sub(r"^(busca\w* .+? en (?:youtube|google)) y ((?:una? )?(?:foto|imagen|video)\w* de .+? en (?:youtube|google))$",r"\1 y busca \2",t)
    if base.ruta=="info":return [base]
    if re.match(r"^(?:no|nunca|como|dime|explicame|si |imagina|supongamos|cuando )\b",t):
        return [base]
    if re.match(r"^(?:busca\w*|busque\w*)\b",t) and re.search(r"\b(?:youtube|google)\b",t):
        if re.search(r"\b(?:contrasena|token|credenciales|correo|portapapeles|confidencial|privad\w*|clave|historial)\b|[@\\]",t):
            return [Tarea("aclarar","Indica solo el tema público que quieres buscar. No envié nada al navegador.")]
    if re.match(r"^(?:abre\w*|busca\w*|busque\w*|haz)\b",t) and re.search(r"\b(?:no (?:lo )?hagas|no abras|no busques|no ejecutes|sin actuar|sin abrir nada|sin internet|solo simula|cancela\w*|olvidalo|detente)\b",t):
        return [Tarea("chat")]
    ajuste=corregida(t)
    if ajuste:return ajuste
    t=re.sub(r"^((?:abre(?:me)?|abrir|entra a|entra en) youtube) en (?:google(?: chrome)?|chrome|el navegador)(?=$|[, ]+(?:para |y )?bus)",r"\1",t)
    t=re.sub(r"^abre (youtube|google) para (busca(?:r|me|rme)? )",r"abre \1 y \2",t)
    if t in ("abre youtube","abrir youtube","entra en youtube","entra a youtube"):return [Tarea("sitio","youtube")]
    if re.search(r"\b(?:google|youtube)\b",t) and re.match(r"^"+MANDATO+r"\b",t) and NO_ACTUAR.search(t):
        return [Tarea("chat")]
    secuencia=compuesta(t)
    if secuencia:
        if len(secuencia)==1 and secuencia[0].ruta=="sitio" and base.ruta=="sitio" and base.destino==secuencia[0].destino and simple(base.consulta)==secuencia[0].consulta:
            return [base]
        return secuencia
    if re.match(r"^(?:busque\w*|busca\w*|abre\w*)\b",t) and "youtube" in t and not NO_ACTUAR.search(t):
        if ALTO.search(t) or re.search(r"\b(?:personal|confidencial|token|clave|privad\w*|mi|mis)\b",t):
            return [Tarea("aclarar","Indica solo el tema público que quieras buscar en YouTube.")]
        if "google" not in t and (p:=busqueda_concreta(t)) and p.destino=="youtube":
            if base.ruta=="sitio" and base.destino==p.destino and simple(base.consulta)==p.consulta:return [base]
            return [p]
    # Recuperar la orden explícita final de una corrección hablada. Nunca se
    # completa una acción con el historial o con una sugerencia del modelo.
    if not ALTO.search(t) and not re.search(r"\b(?:no|nunca|ejemplo|si te|sin abrir|sin buscar|explica\w*|imagina|supongamos|simula)\b",t):
        fin=re.search(r"[.!?] +(?:quiero que|necesito que|te pido que) busques (.{1,175}?) en (youtube|google)$",t)
        if fin and tema_valido(fin[1]) and re.match(r"^(?:si, |ok[, ]|ya |lumbre[, ]|abri\w* |te pedi |puedes )",simple(texto)):
            if not re.search(r"\b(?:y|luego|despues)\b",fin[1]):
                return ordenar("busca "+fin[1]+" en "+fin[2])
        t=re.sub(r"^abrir (youtube|google) y buscar ",r"abre \1 y busca ",t)
        if t.startswith("busques "):return ordenar("busca "+t[8:])
        if t.startswith("abre google y busca ") and base.ruta!="sitio":
            return ordenar("busca en google "+t[len("abre google y busca "):])
    if t in ("youtube","google","arduino ide","chrome"):
        return [Tarea("aclarar","¿Quieres que abra "+("YouTube" if t=="youtube" else t)+" o que busque algo ahí?")]
    if re.search(r"\b(?:solo simula|sin actuar|sin ejecutar acciones|no (?:lo )?hagas|no abras|no busques|a modo de ejemplo)\b",t):
        return [Tarea("chat")]
    # Separar el borrador del permiso de compilar. Ningún resultado de un modelo se interpreta como comandos.
    lang=next((v for k,v in LENGUAJES.items() if re.search(r"\b"+k+r"\b",t)),None)
    orden=LIMITES.sub("",t).strip(" ,.")
    if orden in ("abre arduino ide","abre arduino","abre el ide de arduino"):
        return [Tarea("app","arduino ide")]
    if re.search(r"\b(?:arduino|arduino ide)\b",orden) and re.search(r"\b(?:no (?:lo )?compil\w*|sin compilar)\b",t):
        if re.match(r"^(?:abre|haz|programa|crea|escribe|genera)\b",orden) and "guia " not in orden:
            return [Tarea("codigo","Arduino")]+([Tarea("borrador","arduino ide")] if orden.startswith("abre ") else [])
    if lang and "guia " not in orden and re.match(r"^(?:abre|abrir|escribe\w*|genera\w*|crea\w*|programa\w*|haz\w*|prepara\w*|redacta\w*)\b",orden) and (
            CODIGO.search(orden) or re.search(r"\b(?:escribe|programa|crea) (?:algo|en)\b",orden)):
        if re.search(r"\b(?:compil\w*|ejecut\w*|cargalo|subelo|instala\w*|terminal|cmd|powershell)\b",orden):
            return [Tarea("aclarar","Puedo preparar un borrador. La ejecución, compilación y carga requieren una orden separada.")]
        pasos=[Tarea("codigo",lang)]
        if re.search(r"\b(?:abre|abrir|escribe\w* en|en el bloc de notas|en arduino ide)\b",orden) and not re.search(r"\b(?:sin abrir|solo en el chat)\b",t):
            if "bloc de notas" in orden:pasos.append(Tarea("borrador","bloc de notas"))
            elif lang=="Arduino" and re.search(r"\b(?:abre|abrir|en (?:el )?arduino ide)\b",orden):
                pasos.append(Tarea("borrador","arduino ide"))
        return pasos
    if re.search(r"\b(?:no|nunca|sin abrir|solo explica|sin buscar)\b",t):
        return [Tarea("chat")]
    if base.ruta=="aclarar":
        return [base]
    # Una guía puede compartir el mismo tema con varias búsquedas explícitas.
    guia=GUIA.fullmatch(t)
    if guia:
        tema=re.split(r"(?:[,.;] *| y )(?:a la vez[, ]+)?(?:abre|busca|muestra|encuentra|con |incluye|y abre|y busca)",guia[1],maxsplit=1)[0].strip(" ,.")
        pasos=[Tarea("guia",tema)]
        if tema_valido(tema) and not ALTO.search(t) and re.search(r"\b(?:abre\w*|busca\w*|encuentra\w*)\b",t):
            for site in dict.fromkeys(re.findall(r"\b(?:google|youtube)\b",guia[1][len(tema):])):
                pasos.append(Tarea("sitio",site,"tutorial "+tema))
        return pasos
    if not re.match(r"^"+MANDATO+r"\b",t) or ALTO.search(t):
        return [base]
    dos=re.fullmatch(r"abre (google|youtube) y (google|youtube)",t)
    if dos:return [Tarea("sitio",s) for s in dict.fromkeys(dos.groups())]
    patron=r"(?:en )?(google|youtube)(?: y (?:en )?(google|youtube))?"
    repetido=re.fullmatch(r"(?:busca|abre) (?:un )?tutorial(?:es)? en (google|youtube) y (?:un )?tutorial(?:es)? en (google|youtube) (?:de|sobre|para aprender) (.+)",t)
    if repetido and tema_valido(repetido[3]):
        return [Tarea("sitio",s,"tutorial "+repetido[3]) for s in dict.fromkeys(repetido.groups()[:2])]
    primero=re.fullmatch(r"(?:busca\w*|encuentra\w*|abre) en "+patron+r" (?:un |unos )?(tutorial(?:es)?|videos?) (?:de |sobre |para aprender )?(.+)",t)
    if primero and tema_valido(primero[4]):
        return [Tarea("sitio",s,("tutorial " if primero[3].startswith("tutorial") else "")+primero[4])
                for s in dict.fromkeys(primero.groups()[:2]) if s]
    doble=re.fullmatch(r"(?:busca\w*|encuentra\w*|abre) (?:un |unos )?(?:tutorial(?:es)?|videos?) (?:de |sobre |para aprender )?(.+?) en "+patron,t)
    if doble and tema_valido(doble[1]):
        return [Tarea("sitio",s,("tutorial " if "tutorial" in t else "")+doble[1]) for s in dict.fromkeys(doble.groups()[1:]) if s]
    yt=re.fullmatch(r"(?:abre youtube (?:y |para )|)(?:busca\w*|encuentra\w*) (?:en youtube )?(?:(?:un |unos )?videos? (?:de |sobre )?)?(.+?)(?: en youtube)?",t)
    if yt and ("en youtube" in t or t.startswith("abre youtube ")) and tema_valido(yt[1]) and " y " not in yt[1]:
        return [Tarea("sitio","youtube",yt[1])]
    return [base]

ENLACE=re.compile(r"(?i)https?[:/]|www\.|\b[\w-]+(?:\.[\w-]+)*\.(?:com|org|net|io|app|dev|edu|es|mx|info|xyz|ai|co|me|site|online|tech|cloud|gg|ru|us|cn|de|uk|top|ly|link|zip|exe)\b|\]\(")

def sintaxis_python(codigo):
    # Solo analizar el árbol. Nunca importar ni ejecutar el texto producido.
    if len(codigo)>12000:return False
    try:
        return bool(ast.parse(codigo.strip()).body)
    except (SyntaxError,ValueError,RecursionError):return False

def guia_util(texto,tema):
    """Controles de formato y pertinencia. No validan la exactitud de la guía."""
    if ENLACE.search(texto):return False
    if re.search(r"[\u3040-\u30ff\u3400-\u9fff]",texto) and not re.search(r"[\u3040-\u30ff\u3400-\u9fff]|japones|chino|mandarin",simple(tema)):return False
    if re.search(r"\b(?:instala|instale|descarga|descargue|suscribete|inicia sesion)\b",simple(texto)):return False
    if re.search(r"\bpython\b",simple(tema)):
        bloques=re.findall(r"\x60{3}(?:python|py)?[ \t]*\n(.*?)\x60{3}",texto,re.I|re.S)
        lineas=re.findall(r"(?<!\x60)\x60([^\x60\n]+)\x60(?!\x60)",texto)
        if any(not sintaxis_python(b) for b in bloques):return False
        if any(not sintaxis_python(x) for x in lineas if re.search(r"\bprint\s*\(|(?<![=<>!])=(?!=)",x)):return False
    claves=[w for w in simple(tema).split() if len(w)>2 and w not in ("del","los","las","para","con","por","una","como","sobre")]
    return len(texto)>60 and (not claves or any(w in simple(texto) for w in claves))

def redactar(p,texto,send):
    modelo(send)
    if p.ruta=="guia":
        send("status","Preparando la guía en tu equipo…")
        prompt=("Redacta en español una guía breve para quien comienza en el tema indicado. "
             "Usa el tema literal como título y objetivo. Si el tema es amplio, enseña fundamentos. "
             "Da tres pasos sencillos y un ejercicio con un resultado observable directamente relacionado con esos pasos. "
             "No inventes requisitos, cifras, medidas, proyectos, acciones ya realizadas ni recursos consultados. "
             "Si falta un dato, omítelo. No pidas más información. Máximo 140 palabras. Evita enlaces, "
             "descargas, instalación y sitios web. El alumno ya tiene sus herramientas.")
        if "python" in simple(p.destino):prompt+=" En código usa identificadores válidos sin espacios. Por ejemplo usa cantidad_total."
        guia=preguntar(prompt,"Tema de estudio: "+p.destino,limit=650)
        if not guia_util(guia,p.destino):
            send("status","Revisando una guía con contenido dudoso…")
            guia=preguntar("Escribe solo tres consejos prácticos sobre el tema indicado en español. "
                "Incluye un ejercicio mental sencillo. Sin webs, instalaciones ni direcciones. Máximo 90 palabras.",
                "Tema de estudio: "+p.destino,limit=400)
            if not guia_util(guia,p.destino):
                raise Aviso("Descarté la guía porque no pude validar su contenido. No inicié acciones en el equipo.")
        return guia
    send("status","Preparando un borrador en "+p.destino+"…")
    raw=preguntar("Genera exclusivamente código fuente breve y legible en "+p.destino+
        ". Es un borrador para revisar. Sin instrucciones de terminal, sin compilar ni ejecutar. Usa hasta 850 caracteres. "
        "Para Arduino usa setup y loop. Evita comentarios de instalación y delimitadores Markdown.",texto,limit=1000,perfiles=("codigo",))
    bloque=re.search(r"\x60{3}[^\n]*\n(.*?)\x60{3}",raw,re.S)
    borrador=(bloque[1] if bloque else raw).strip()
    if p.destino=="Python" and not sintaxis_python(borrador):
        raise Aviso("El borrador de Python tiene errores de sintaxis. No lo escribí en el editor ni lo ejecuté.")
    return borrador

def etiqueta(p):
    if p.ruta=="cuenta":return "Hacer una suma aleatoria en Calculadora"
    if p.ruta=="sitio":
        site={"imagenes":"Google Imágenes","google":"Google","youtube":"YouTube"}.get(p.destino,p.destino)
        return ("Buscar «"+p.consulta+"» en " if p.consulta else "Abrir ")+site
    if p.ruta=="app":return "Abrir "+p.destino
    if p.ruta=="borrador":return "Escribir en un documento nuevo de "+p.destino+" sin compilar"
    if p.ruta=="guia":return "Preparar la guía de "+p.destino
    return "Redactar el código en "+p.destino

def ejecutar(pasos,texto,send,stop,ask,voz=False,verificadas=None,incidencias=None):
    import motor
    pasos=[p for p in pasos if p.ruta in REDACTAR]+[p for p in pasos if p.ruta in VISIBLES]
    avance=motor.Avance(motor.plan_acciones(pasos,etiqueta),send,stop)
    if len(pasos)>1:send("plan","\n".join(f"{i}. {etiqueta(p)}" for i,p in enumerate(pasos,1)))
    partes=[]
    contenido=""
    visibles=[p for p in pasos if p.ruta in VISIBLES]
    inicial=None
    if visibles and any(p.ruta in REDACTAR for p in pasos):
        from manos import Manos
        inicial=Manos.frente_inicial()
    for p in pasos:
        if p.ruta in REDACTAR:
            avance.antes(avance.n)
            contenido=redactar(p,texto,send)
            if not contenido.strip():raise Aviso("Falta el contenido solicitado. Detuve los pasos siguientes.")
            avance.hecho()
            titulo="Guía del modelo local · "+p.destino if p.ruta=="guia" else "Borrador de "+p.destino+" sin compilar ni ejecutar"
            if voz:
                send("plan",titulo+"\n\n"+contenido)
                partes.append("Dejé "+("la guía" if p.ruta=="guia" else "el código sin ejecutar")+" en el chat.")
            else:partes.append(titulo+"\n\n"+contenido)
    if visibles and not stop.is_set():
        from manos import Manos
        prefs.marcar("mixto" if partes else "control",*prefs.usados)
        i=1
        try:
            with Manos(send,stop,ask).sesion() as manos:
                if inicial is not None:manos.mismo_frente(inicial)
                for i,p in enumerate(visibles,1):
                    if stop.is_set():break
                    avance.antes(avance.n)
                    send("status",f"{i+len(pasos)-len(visibles)} de {len(pasos)} · {etiqueta(p)}")
                    if p.ruta=="app":
                        manos.programa(p.destino)
                        partes.append("Verifiqué que "+p.destino+" está al frente.")
                    elif p.ruta=="sitio":
                        evidencia=manos.navegar(direccion(p))
                        accion=etiqueta(p)
                        mensaje="Verifiqué la dirección en el navegador para "+accion[0].lower()+accion[1:]+"."
                        if evidencia=="video":mensaje+=" Vi al menos un enlace de video en los resultados."
                        if evidencia=="sin_video":mensaje+=" No pude confirmar videos visibles."
                        partes.append(mensaje)
                        if verificadas is not None and p.consulta:verificadas.append(p)
                    elif p.ruta=="cuenta":
                        partes.append(manos.cuenta_aleatoria())
                    else:
                        manos.borrador(p.destino,contenido)
                        partes.append("Comprobé el borrador en el editor. Sigue sin guardar.")
                    if stop.is_set():break
                    if p.ruta=="sitio" and evidencia=="sin_video":
                        motor.registrar("sitio","sin evidencia de video")
                        send("status","Dirección comprobada. No pude verificar los videos visibles.")
                    else:
                        motor.registrar(p.destino if p.ruta=="app" else p.ruta,"verificado")
                    avance.hecho()
        except (Aviso,OSError) as e:
            if incidencias is not None and not stop.is_set():
                actual=visibles[i-1]
                if actual.ruta in ("app","borrador") and isinstance(e,Aviso) and re.fullmatch(
                        r"Acción detenida antes de escribir [^\n]{1,65} en buscar\.",str(e)):
                    incidencias.append(("buscar-detenido",actual.destino))
            if not stop.is_set():motor.registrar(visibles[i-1].ruta,"interrupción")
            if len(pasos)>1:
                partes.append(f"Me detuve en el paso {i+len(pasos)-len(visibles)} de {len(pasos)}. "+("No inicié los pasos siguientes." if i<len(visibles) else ""))
            partes.append(str(e) if isinstance(e,Aviso) else "Windows no confirmó la entrada. No la repetí.")
    return "\n\n".join(partes)
