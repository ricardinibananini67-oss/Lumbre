"""Identidad, catálogo y preferencias locales. No contienen permisos ni instrucciones de entrada."""
import json
import re
import subprocess
from pathlib import Path
from dataclasses import dataclass, field

CARPETA=Path.home()/".lumbre"
ARCHIVO=CARPETA/"perfiles.json"
LMS=Path.home()/".lmstudio/bin/lms.exe"
VISION="qwen/qwen3-vl-4b"
VISUAL_ID="freefall-vision"
TITULOS={
    "base":"General", "chat":"Conversación", "voz":"Llamada", "plan":"Planificación",
    "control":"Ratón y teclado", "codigo":"Programación", "web":"Navegación web",
    "descargas":"Descargas", "simular":"Simulación", "ejecutar":"Ejecución"}
BASE={
    "base":"Habla en español de México. Sé claro y directo. Conserva el objetivo y las restricciones que te haya dado.",
    "chat":"Responde primero a la pregunta. Si falta un destino para realizar una tarea, pide solo ese dato.",
    "voz":"Usa frases breves y naturales. Evita leer direcciones largas y símbolos en voz alta.",
    "plan":"Divide el trabajo en pasos verificables. Mantén los nombres, extensiones, cantidades y ubicaciones.",
    "control":"Comprueba el foco y el resultado visible antes de continuar. Evita repetir una escritura.",
    "codigo":"Escribe código legible, con nombres descriptivos y comentarios breves donde ayuden.",
    "web":"Distingue abrir una página, buscar un tema y verificar un resultado. Respeta el sitio pedido.",
    "descargas":"Distingue enlaces encontrados, archivos en curso y descargas comprobadas en disco.",
    "simular":"Explica qué ocurriría en condicional y deja claro que es una simulación.",
    "ejecutar":"Distingue el objetivo, los pasos completados y lo que falta verificar."}
AYUDA={
    "base":"Se combina con el perfil de cada consulta al modelo local.",
    "chat":"Se usa para responder por escrito y preparar guías de aprendizaje.",
    "voz":"Se suma a Conversación durante las llamadas. El dictado sigue usando Whisper.",
    "plan":"Orienta al modelo cuando propone pasos para una tarea de pantalla.",
    "control":"Orienta la planificación de pantalla. Los controles de Windows validan cada entrada.",
    "codigo":"Se usa en los borradores de Python, Java y Arduino. No autoriza su ejecución.",
    "web":"Para consultas web y planes del navegador. Al personalizarlo, verás una nota del modelo antes de navegar.",
    "descargas":"Al personalizarlo, el modelo explica el objetivo antes de revisar los enlaces. No elige archivos.",
    "simular":"Se aplica a planes simulados. Las acciones reales permanecen bloqueadas.",
    "ejecutar":"Se aplica a planes de ejecución. Solo la interfaz puede conceder permisos."}
MAX=1400
CONTEXTO=8192
RESPUESTA=1300

def limites(contexto,respuesta):
    if type(contexto) is not int or type(respuesta) is not int or not 2048<=contexto<=32768 or not 128<=respuesta<=8192 or respuesta>contexto-512:
        raise ValueError("límites de tokens")
    return contexto,respuesta

def clave_valida(k):
    return isinstance(k,str) and bool(re.fullmatch(r"[a-zA-Z0-9][\w./@:+-]{0,200}",k)) and ".." not in k

def inventario(op="ls"):
    res=subprocess.run([str(LMS),op,"--json"],capture_output=True,timeout=8,
                       stdin=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW,check=True)
    lst=json.loads(res.stdout)
    if not isinstance(lst,list):raise ValueError("catálogo")
    return [m for m in lst if isinstance(m,dict) and m.get("type")=="llm" and clave_valida(m.get("modelKey"))]

def catalogo():
    return {m["modelKey"]:str(m.get("displayName") or m["modelKey"])[:140] for m in inventario()}

@dataclass
class Config:
    modelo:str=VISION
    nombre:str="Lumbre"
    perfiles:dict=field(default_factory=dict)
    contexto_tokens:int=CONTEXTO
    respuesta_tokens:int=RESPUESTA
    def obtener(self,k):
        return self.perfiles.get(self.modelo,{}).get(k,BASE[k])
    def personalizado(self,k):
        return self.obtener(k)!=BASE[k]
    def instrucciones(self,claves):
        return {TITULOS[k]:self.obtener(k) for k in dict.fromkeys(("base",*claves)) if self.obtener(k)}

def cargar(path=None):
    p=path or ARCHIVO
    if not p.exists():return Config()
    if p.stat().st_size>512000:raise ValueError("perfiles")
    obj=json.loads(p.read_text(encoding="utf-8-sig"))
    if not isinstance(obj,dict) or obj.get("version")!=1:raise ValueError("versión")
    c=Config(obj.get("modelo"),obj.get("nombre"),obj.get("perfiles"))
    c.contexto_tokens,c.respuesta_tokens=limites(obj.get("contexto_tokens",CONTEXTO),obj.get("respuesta_tokens",RESPUESTA))
    if not clave_valida(c.modelo) or not isinstance(c.nombre,str) or not re.fullmatch(r"[\wáéíóúÁÉÍÓÚñÑ -]{1,20}",c.nombre) or not c.nombre.strip():
        raise ValueError("identidad")
    if not isinstance(c.perfiles,dict):raise ValueError("perfiles")
    for model,row in c.perfiles.items():
        if not clave_valida(model) or not isinstance(row,dict):raise ValueError("modelo")
        for k,v in row.items():
            if k not in BASE or not isinstance(v,str) or len(v)>MAX or "\0" in v:raise ValueError("perfil")
    return c

def panel():
    aviso=""
    try:cfg=cargar()
    except (ValueError,OSError):
        cfg=Config()
        aviso="El archivo de preferencias es inválido. Se usarán los valores iniciales hasta que guardes."
    try:lista=catalogo()
    except (ValueError,OSError,subprocess.SubprocessError):lista={}
    if not lista:
        lista={VISION:"Qwen3 VL 4B"}
        aviso="LM Studio no devolvió el catálogo. Usa Actualizar para volver a consultarlo."
    if cfg.modelo not in lista:
        lista[cfg.modelo]=cfg.modelo+" · no disponible"
        aviso="El modelo guardado no está disponible. Selecciona uno instalado."
    return dict(version=1,modelo=cfg.modelo,nombre=cfg.nombre,perfiles=cfg.perfiles,
                contexto_tokens=cfg.contexto_tokens,respuesta_tokens=cfg.respuesta_tokens,
                modelos=lista,titulos=TITULOS,orden=list(TITULOS),ayuda=AYUDA,base=BASE,aviso=aviso,limite=MAX)

# El puente de Windows crea un proceso independiente por petición.
actual=Config()
usados=[]
origen=""
def iniciar(config):
    global actual,origen
    actual=config
    origen=""
    usados.clear()

def marcar(tipo,*claves):
    global origen
    origen=tipo
    usados[:]=list(dict.fromkeys(claves))

def descripcion():
    return " · ".join(TITULOS[k] for k in usados)

def alias(key):
    if key==VISION:return VISUAL_ID
    import hashlib
    return "lumbre-"+hashlib.sha256(key.encode()).hexdigest()[:16]
