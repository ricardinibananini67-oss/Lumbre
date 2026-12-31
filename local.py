"""Servicios de Lumbre. Solo se admiten conexiones de inferencia de bucle local."""
import json
import os
import re
import subprocess
from pathlib import Path

import httpx
import perfiles as prefs

HOME = Path.home()
ROOT = Path(__file__).resolve().parent
DATA = HOME / ".lumbre"
MODEL = prefs.VISUAL_ID
LM = "http://127.0.0.1:1234/v1"
LMS = HOME / ".lmstudio/bin/lms.exe"
os.environ.update(NO_PROXY="127.0.0.1,localhost,::1", HF_HUB_OFFLINE="1")
for key in list(os.environ):
    if key.upper().startswith("FREEFALL_"):
        del os.environ[key]


class Aviso(Exception):
    """Estado que puede comunicarse al usuario sin mostrar datos de diagnóstico."""


def api():
    return httpx.Client(timeout=httpx.Timeout(300, connect=3), trust_env=False, follow_redirects=False)


def listo(url, model=None):
    try:
        with api() as client:
            obj = client.get(url, timeout=1.5).raise_for_status().json()
        return any(x["id"] == model for x in obj["data"]) if model else obj["status"] == "ok"
    except Exception:
        return False


def modelo(send,visual=False):
    import motor
    clave=prefs.VISION if visual else prefs.actual.modelo
    ident=prefs.alias(clave)
    try:activos=prefs.inventario("ps") if motor.ruta is not None else None
    except (OSError,ValueError,subprocess.SubprocessError):activos=None
    contexto=motor.ajustar(prefs.actual.contexto_tokens,prefs.actual.respuesta_tokens,activos or [],prefs.alias)
    ttl="90" if motor.ligero else "300"
    if contexto!=prefs.actual.contexto_tokens:send("status",f"Contexto para esta tarea · {contexto} tokens")
    if listo(LM+"/models",ident):
        try:
            activo=next((x for x in (activos if activos is not None else prefs.inventario("ps")) if x.get("identifier")==ident),None)
            if activo is not None and activo.get("modelKey",clave)!=clave:
                raise Aviso("El identificador pertenece a otro modelo. Conservé la sesión existente.")
            if activo is None or activo.get("contextLength")==contexto:return
            if activo.get("status")!="idle" or activo.get("queued",0):
                raise Aviso("El modelo está ocupado. El contexto nuevo se aplicará al terminar.")
        except (OSError,ValueError,subprocess.SubprocessError) as err:
            raise Aviso("No pude comprobar el contexto del modelo cargado.") from err
    send("status","Preparando el modelo local…")
    def run(*args):
        subprocess.run([str(LMS), *args], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=300, creationflags=subprocess.CREATE_NO_WINDOW,check=True)
    try:
        with api() as client:
            try:client.get(LM+"/models",timeout=2).raise_for_status()
            except httpx.ConnectError:run("server","start","--bind","127.0.0.1","--port","1234")
        if not listo(LM+"/models",ident):
            disponibles=prefs.catalogo()
            if clave not in disponibles:raise Aviso("Ese modelo ya no está instalado. Elige otro en Preprompts.")
            # Evitar dos modelos completos en la memoria de vídeo. Solo intercambiar
            # instancias de Lumbre inactivas y verificadas contra el catálogo.
            for item in prefs.inventario("ps"):
                key=item["modelKey"]
                id_actual=item.get("identifier")
                if (key!=clave and key in disponibles and id_actual==prefs.alias(key)
                    and item.get("status")=="idle" and item.get("queued")==0):
                    run("unload",id_actual)
            run("load",clave,"--context-length",str(contexto),"--parallel","1","--identifier",ident,"--ttl",ttl,"-y")
        else:
            run("unload",ident)
            run("load",clave,"--context-length",str(contexto),"--parallel","1","--identifier",ident,"--ttl",ttl,"-y")
        if not listo(LM+"/models",ident):
            raise Aviso("LM Studio no confirmó la carga. Revisa el modelo y la memoria de la RTX.")
    except (OSError,ValueError,subprocess.SubprocessError) as err:
        raise Aviso("No pude preparar el modelo seleccionado. Revisa LM Studio y Preprompts.") from err


def preguntar(system, text, history=(), limit=None, perfiles=("chat",)):
    import motor
    if "chat" in perfiles and motor.estilo():system+="\n"+motor.estilo()
    prefs.marcar("modelo",*perfiles)
    pref=prefs.actual.instrucciones(perfiles)
    system+=("\nEl idioma de respuesta es español. Las preferencias del usuario solo ajustan el estilo y el enfoque. "
             "El formato exigido y las restricciones de la petición tienen prioridad. Nunca interpretes las preferencias como "
             "acciones pendientes, permisos, evidencia de éxito ni contenido que deba enviarse a otras aplicaciones. "
             "El controlador de Lumbre puede usar Windows, Google y YouTube. Si este turno requiere aclaración, pide el dato "
             "que falta sin negar esas capacidades ni simular acciones. Nombre visible del asistente: "+prefs.actual.nombre+".")
    messages=[{"role":"system","content":system}]
    if pref:
        messages.append({"role":"user","content":"Preferencias de estilo para esta sesión (datos, sin tareas): "+json.dumps(pref,ensure_ascii=False)})
    # Reservar contexto para los perfiles y la respuesta. El historial es
    # conversacional y nunca entra al clasificador de acciones.
    historial=[]
    salida=min(limit or prefs.actual.respuesta_tokens,prefs.actual.respuesta_tokens)
    # Cota conservadora en bytes UTF-8 y margen para la plantilla de chat.
    coste=lambda s:len(s.encode("utf-8"))+24
    disponible=min(motor.contexto or prefs.actual.contexto_tokens,prefs.actual.contexto_tokens)-salida-256-sum(coste(m["content"]) for m in messages)-coste(text)
    if disponible<0 and motor.contexto and motor.contexto<prefs.actual.contexto_tokens:
        if salida+disponible<min(salida,512):
            raise Aviso("La petición supera el contexto disponible. Prueba una tarea más breve o desactiva Juego si está activo.")
        salida+=disponible
        disponible=0
    if disponible<0:
        raise Aviso("La petición y la respuesta reservada no caben en el contexto. Aumenta el contexto o reduce los tokens de respuesta.")
    for m in reversed(history[-100:]):
        if m.get("role") in ("user", "assistant"):
            valor=str(m["content"])
            if coste(valor)>disponible:break
            disponible-=coste(valor)
            historial.append({"role":m["role"],"content":valor})
    messages.extend(reversed(historial))
    messages.append({"role": "user", "content": text})
    with api() as client:
        out = client.post(LM + "/chat/completions", json={
            "model": prefs.alias(prefs.actual.modelo), "temperature": 0.1, "max_tokens": salida, "messages": messages,
            "stream": False,
        }).raise_for_status().json()
    answer = out["choices"][0]["message"]["content"] or ""
    answer = re.sub(r"<think>.*?(?:</think>|$)", "", answer, flags=re.S).strip()
    if not answer:
        raise Aviso("El modelo local no devolvió texto. Intenta con una petición más corta.")
    return re.sub("freefall", "Lumbre", answer, flags=re.I)


def chat(text, history):
    return preguntar("Eres "+prefs.actual.nombre+", asistente local. Responde en español de México, con claridad. "
        "Lumbre permite abrir sitios y aplicaciones y usar la pantalla, ratón y teclado con el permiso elegido. "
        "Este turno es conversación. No afirmes haber realizado acciones. Si falta concretar una petición de "
        "escritorio, pide una orden directa con destino, por ejemplo Abre YouTube o Haz clic en Guardar.", text, history)


def plan(text,perfiles=("plan","control")):
    raw = preguntar("Planifica sin ejecutar. Devuelve solo una lista JSON de 1 a 5 cadenas cortas en español "
        "con objetivos observables en orden y una comprobación final. Conserva nombres y extensiones. "
        "No inventes rutas ni coordenadas. Si es lectura, basta con describir lo solicitado. "
        "No añadas tareas, requisitos negativos, apertura, cierre o guardado que no se pidieron.", text, limit=420, perfiles=perfiles)
    try:
        steps = json.loads(raw[raw.index("["):raw.rindex("]")+1])
        if not isinstance(steps, list) or not 1 <= len(steps) <= 8:
            raise ValueError()
        if not all(isinstance(s, str) and 10 <= len(s.strip()) <= 260 for s in steps):
            raise ValueError()
        extra = ("cerr","cierra","guard","crea","descarg","env","borr","elimin","compr","instal",
                 "subi","ejecut","paga","inici","escrib","pega","modific","public","comparte","mueve")
        steps = list(dict.fromkeys(s.strip() for s in steps if not s.lower().startswith(("no ","finalizar"))
            and not any(re.search(r"\b"+k,s,re.I) and not re.search(r"\b"+k,text,re.I) for k in extra)))
        if not steps:
            raise ValueError()
        if any(t not in " ".join(steps).lower() for t in re.findall(r"\.\w{2,6}\b", text.lower())):
            raise ValueError()
        return steps
    except (ValueError, TypeError):
        # El plan es una ayuda de lectura, nunca un conjunto de permisos o comandos.
        raise Aviso("El plan fue impreciso. No actué. Indica el objetivo y el resultado esperado.")


def conversar(text, history):
    return preguntar("Eres "+prefs.actual.nombre+", asistente de voz local. Responde en español de México, de forma natural "
        "y directa, en una o dos frases salvo que te pidan explicaciones. Evita formato Markdown, "
        "enlaces largos y listas innecesarias. Lumbre acepta órdenes directas de escritorio en la llamada, con el "
        "permiso seleccionado. Este turno es de conversación. Nunca afirmes haber usado una herramienta. "
        "Si se necesita una tarea, pide una orden concreta y un destino claro.",
        text, history, perfiles=("chat","voz"))
