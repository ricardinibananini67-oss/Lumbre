"""Estado compartido entre modelos. Solo datos descriptivos, nunca autorizaciones."""
from contextlib import closing
from pathlib import Path
from dataclasses import dataclass
import os
import re
import sqlite3
import subprocess
import time

ruta=None
ligero=False
contexto=None
gpu=None
aviso=""
ESTILOS={"breve":"Responde de forma breve.","paso a paso":"Explica paso a paso.",
         "con ejemplos":"Incluye ejemplos cortos.","normal":""}
AYUDAS={"firma":"Respeta los nombres y el número de argumentos de cada función.",
        "agrupacion":"Comprueba cada resumen por separado con dos grupos y una colección vacía.",
        "sintaxis":"Usa bloques sencillos y cierra comillas y paréntesis.",
        "logica":"Verifica manualmente un caso normal y uno de entrada inválida antes de responder.",
        "contrato":"Comprueba los tipos devueltos y conserva todos los campos solicitados.",
        "nombres":"Usa un identificador por nombre. Utiliza guiones bajos, sin espacios internos en nombres de variables ni métodos.",
        "utf8":"Al abrir archivos, usa exactamente encoding='utf-8' una sola vez por llamada.",
        "positivos":"Para enteros positivos rechaza cero, negativos y fracciones antes de convertir. Cero es válido solo si se admite explícitamente.",
        "enteros":"Si se exigen enteros, valida cada parámetro por separado antes de calcular. Distingue los que aceptan cero de los estrictamente positivos.",
        "mediciones":"Convierte la magnitud con float(valor) directamente. También puede llegar como número. No llames a strip sobre números.",
        "columnas":"Para CSV usa csv.DictReader y csv.DictWriter. Conserva comillas, comas y cabeceras incluso con una lista vacía.",
        "excepcion":"Usa assertRaises para el tipo de excepción, sin adivinar el mensaje exacto.",
        "inicio":"En leer(ruta), captura FileNotFoundError y devuelve [] en el primer uso. No ocultes errores de formato.",
        "vinculo":"Importa la función ya disponible en logica y llámala desde main sin volver a definirla."}

def bd(sql,*valores):
    global aviso
    if ruta is None:return []
    try:
        with closing(sqlite3.connect(ruta,timeout=1)) as con,con:
            con.execute("PRAGMA trusted_schema=OFF")
            return con.execute(sql,valores).fetchall()
    except sqlite3.Error:
        aviso="Memoria local no disponible. Puedes seguir trabajando sin historial."
        return []

def activar(archivo=None):
    global ruta,ligero,contexto,aviso,gpu
    contexto=gpu=None
    aviso="";ligero=False
    ruta=archivo or Path.home()/".lumbre"/"memoria.sqlite3"
    try:
        if ruta.parent.is_symlink() or ruta.parent.is_junction() or ruta.is_symlink():raise OSError()
        ruta.parent.mkdir(exist_ok=True)
    except OSError:
        ruta=None
        aviso="La memoria local no está disponible."
        return
    bd("CREATE TABLE IF NOT EXISTS opciones(k TEXT PRIMARY KEY,v TEXT)")
    bd("CREATE TABLE IF NOT EXISTS proyectos(id TEXT PRIMARY KEY,lenguaje TEXT,tipo TEXT,hechos INTEGER,total INTEGER,fecha INTEGER)")
    bd("CREATE TABLE IF NOT EXISTS experiencia(tarea TEXT,evento TEXT,veces INTEGER,PRIMARY KEY(tarea,evento))")
    ligero=opcion("ligero")=="si"

def opcion(k):
    valor=bd("SELECT v FROM opciones WHERE k=?",k)
    return valor[0][0] if valor else ""

def proyecto(ident,plan,n):
    bd("INSERT OR REPLACE INTO proyectos VALUES(?,?,?,?,?,?)",ident,plan.lenguaje,plan.tipo,n,len(plan.archivos),time.time_ns())

def registrar(tipo,evento):
    if not re.fullmatch(r"[\w .-]{1,55}",tipo) or not re.fullmatch(r"[\w .-]{1,55}",evento):return
    bd("INSERT INTO experiencia VALUES(?,?,1) ON CONFLICT(tarea,evento) DO UPDATE SET veces=veces+1",tipo,evento)

def clase(error):
    msg=str(error).lower()
    if "lector csv" in msg:return "columnas"
    if "tipo de error" in msg:return "excepcion"
    if "codificación" in msg:return "utf8"
    if "entero positivo" in msg:return "positivos"
    if "magnitud" in msg:return "mediciones"
    if "firma" in msg or "argumento" in msg:return "firma"
    if "sintaxis" in msg or "línea" in msg:return "sintaxis"
    return "contrato"

def aprendido(tipo):
    datos=bd("SELECT evento FROM experiencia WHERE tarea=? AND evento LIKE 'resuelto-%' ORDER BY veces DESC,evento LIMIT 3",tipo)
    return "".join("\n"+AYUDAS[x[0][9:]] for x in datos if x[0][9:] in AYUDAS)

def espera_app(app):
    # Aprender solo plazos de comprobación. No reutilizar coordenadas ni clics.
    contadores=dict(bd("SELECT evento,veces FROM experiencia WHERE tarea=?",app))
    lentas=contadores.get("inicio lento",0)+contadores.get("sin confirmar",0)
    plazo=18 if app=="arduino ide" else 6
    if lentas and lentas*4>=contadores.get("inicio normal",0):plazo+=5
    return plazo

async def esperar_cambio_ventana(antes,frente,stop,plazo=8):
    """Da tiempo al inicio sin enviar otra entrada. La espera es cancelable."""
    import asyncio
    fin=time.monotonic()+plazo
    while not stop.is_set() and time.monotonic()<fin:
        pausa=getattr(stop,"pausa",None)
        if pausa is not None and pausa.is_set():
            await asyncio.sleep(.2)
            continue
        actual=frente()
        if actual and actual!=antes:return True
        await asyncio.sleep(.2)
    return False

def estilo():
    return ESTILOS.get(opcion("estilo"),"")

def medir():
    global gpu
    if gpu is None:
        gpu=()
        exe=Path(os.environ.get("SystemRoot",r"C:\Windows"))/"System32"/"nvidia-smi.exe"
        try:
            r=subprocess.run([str(exe),"--query-gpu=memory.total,memory.free","--format=csv,noheader,nounits"],
                 stdin=subprocess.DEVNULL,capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW,timeout=2,check=True)
            total,libre=map(int,r.stdout.splitlines()[0].split(b","))
            if 0<=libre<=total:gpu=(total,libre)
        except (OSError,ValueError,IndexError,subprocess.SubprocessError):pass
    return gpu

def ajustar(maximo,respuesta,activos,alias):
    global contexto
    contexto=maximo
    if ruta is None:return contexto
    memoria=medir()
    tope=4096 if ligero else maximo
    if memoria:
        total,libre=memoria
        # Contar los pesos que Lumbre podrá volver a usar o liberar antes de cargar.
        propios=sum((m.get("sizeBytes") or 0)//1048576 for m in activos
                    if m.get("identifier")==alias(m["modelKey"]) and not m.get("queued"))
        presupuesto=min(total,libre+propios)
        if presupuesto<4608:tope=min(tope,4096)
        elif presupuesto<7680:tope=min(tope,8192)
        elif presupuesto<12288:tope=min(tope,16384)
    contexto=min(maximo,max(tope,respuesta+2048))
    return contexto

def informe():
    mem=medir()
    partes=["Memoria en este equipo", "Modo de juego "+("activo" if ligero else "inactivo"),
        ("VRAM libre · %d de %d MiB"%(mem[1],mem[0])) if mem else "VRAM sin medición",
        "Estilo compartido · "+(opcion("estilo") or "normal"),"\nProyectos recientes"]
    filas=bd("SELECT id,lenguaje,hechos,total FROM proyectos ORDER BY fecha DESC LIMIT 8")
    partes.extend([f"{i} · {l} · {n}/{m} · "+("archivos listos" if n==m else "pendiente") for i,l,n,m in filas] or ["Sin actividad registrada."])
    partes.append("\nExperiencia entre modelos")
    partes.extend([f"{t} · {e.replace('resuelto-','corrección de ')} × {v}" for t,e,v in
        bd("SELECT tarea,evento,veces FROM experiencia ORDER BY veces DESC,tarea LIMIT 12")] or ["Sin resultados registrados."])
    partes.extend(["\nEn Chat escribe «Recuerda mi estilo paso a paso», «Recuerda mi estilo breve», «Recuerda mi estilo con ejemplos» o «Recuerda mi estilo normal».",
        "Usa «Reanuda proyecto» seguido del identificador para recuperar un pendiente. Los archivos se vuelven a comprobar. Para limpiar el historial, haz clic derecho en Memoria."])
    return aviso or "\n".join(partes)

def gestionar(modo,texto,send):
    global ligero
    t=texto.strip().lower().rstrip(".")
    if modo=="panel":
        if t=="modo de juego":
            bd("INSERT OR REPLACE INTO opciones VALUES('ligero',?)","no" if ligero else "si")
            ligero=opcion("ligero")=="si"
            respuesta="Modo de juego "+("activo" if ligero else "inactivo")+". Se aplicará al preparar el modelo para la siguiente tarea."
        elif t=="vaciar memoria":
            for tabla in ("proyectos","experiencia"):bd("DELETE FROM "+tabla)
            bd("DELETE FROM opciones WHERE k='estilo'")
            respuesta="Borré el índice, el estilo y los contadores. Los proyectos siguen en disco."
        else:respuesta=informe()
        send("resources",light=ligero)
    elif modo=="chat" and t.startswith("recuerda mi estilo ") and t[19:] in ESTILOS:
        bd("INSERT OR REPLACE INTO opciones VALUES('estilo',?)",t[19:])
        respuesta="Estilo compartido guardado · "+t[19:]
    else:return False
    send("result",aviso or respuesta)
    return True

def punto(stop):
    pausa=getattr(stop,"pausa",None)
    while pausa is not None and pausa.is_set() and not stop.is_set():stop.wait(.08)
    return not stop.is_set()

@dataclass(frozen=True)
class Paso:
    titulo:str
    verificar:str
    requiere:tuple=()

@dataclass(frozen=True)
class Encargo:
    objetivo:str
    limites:tuple
    faltantes:tuple
    criterios:tuple

def encargo(pedido,criterios=(),faltantes=()):
    partes=re.split(r"(?i)(?:(?:[.;,]\s*|\s+y\s+|\s+)(?=(?:sin |no |nunca |solo |evita )))",pedido.strip())
    limites=tuple(p.strip(" .,;") for p in partes if re.match(r"(?i)^(?:no |sin |nunca |solo |evita )",p))
    return Encargo(pedido.strip(),limites,tuple(faltantes),tuple(criterios))

def plan_pantalla(texto,live):
    # El plan es descriptivo. Nunca divide órdenes para ejecutarlas por separado.
    from acciones import simple
    from local import Aviso
    t=simple(texto)
    if re.fullmatch(r"(?:haz|abre|edita|borra|escribe|descarga|pulsa|haz clic en)(?: eso| algo| todo| lo de antes| el primero)?",t):
        raise Aviso("Falta un destino concreto. Indica la ventana y el resultado esperado.")
    solo_lectura=not live or re.search(r"\b(?:solo (?:observa|lee|lectura)|sin (?:realizar )?cambios|sin tocar|no hagas clic)\b",t)
    criterios=[]
    if solo_lectura:
        criterios.append("Observar sin enviar entradas y distinguir lo visible de lo que falta por confirmar.")
    else:
        criterios.append("Comprobar el foco y el destino antes de cada entrada.")
        if re.search(r"\b(?:escrib\w*|teclea\w*|pega\w*)\b",t):
            criterios.append("Contrastar el texto visible con el pedido y evitar duplicados.")
        if re.search(r"\b(?:guarda|guardar|salvar|save)\b",t) and not re.search(r"\b(?:sin|no|nunca) (?:lo )?(?:guard\w*|salvar|save)\b",t):
            criterios.append("Distinguir cambios en el editor de un guardado comprobado en disco.")
        criterios.append("Comprobar el resultado tras cada cambio de pantalla. Detenerse si cambia el destino.")
    ficha=encargo(texto,criterios)
    return ["Objetivo · "+ficha.objetivo]+["Límite · "+x for x in ficha.limites]+list(ficha.criterios)

def plan_proyecto(plan):
    pasos=[]
    for nombre,nota in plan.archivos:
        indices=tuple(range(len(pasos)))
        if plan.tipo=="modular":
            depende={"logica.py":(), "datos.py":("logica.py",), "consultas.py":("logica.py",),
                     "principal.py":("logica.py","datos.py","consultas.py"),"pruebas.py":("logica.py",)}
            if nombre in depende:
                indices=tuple(i for i,p in enumerate(pasos) if p.titulo in depende[nombre])
        pasos.append(Paso(nombre,nota,indices))
    return pasos

def plan_acciones(pasos,etiqueta):
    controles={"app":"Ventana al frente","sitio":"Dirección de destino y consulta","cuenta":"Resultado en la calculadora",
        "borrador":"Leer el borrador sin compilar","guia":"Respuesta local disponible","codigo":"Revisar el borrador"}
    return [Paso(etiqueta(p),controles.get(p.ruta,"Comprobar el resultado"),(i-1,) if i else ()) for i,p in enumerate(pasos)]

class Avance:
    def __init__(self,pasos,send,stop,hechos=0):
        self.pasos=pasos
        self.send=send
        self.stop=stop
        self.n=hechos

    def antes(self,indice):
        from local import Aviso
        p=self.pasos[indice]
        if indice!=self.n or any(j>=self.n for j in p.requiere):raise Aviso("Queda un paso previo por verificar.")
        self.send("activity",p.titulo,value=self.n,total=len(self.pasos),check=p.verificar,
                  steps=[x.titulo for x in self.pasos])
        if not punto(self.stop):raise Aviso("Tarea cancelada.")

    def hecho(self):
        self.n+=1
        self.send("activity","Comprobado",value=self.n,total=len(self.pasos),check="",
                  steps=[x.titulo for x in self.pasos])

