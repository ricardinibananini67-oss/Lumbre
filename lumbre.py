"""Puente por tuberías entre la interfaz y una sola tarea de Lumbre."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import base64
import json
import os
import queue
import threading
import traceback
import uuid
import perfiles as prefs
import dialogo as dialog
import proyectos
import motor

from local import Aviso, ROOT, LM, MODEL, chat, conversar, listo, modelo, httpx
from indicador import cursor
from acciones import Tarea, confirmar, NIVELES, INFO
from secuencias import ordenar, ejecutar, VISIBLES, REDACTAR

canal=sys.stdout.buffer
lock=threading.Lock()
stop=threading.Event()
stop.callback=None
stop.pausa=threading.Event()
answers=queue.Queue()


def send(kind,text="",**fields):
    if kind in ("plan","result","error"):
        fields["origin"]=prefs.origen or "control"
        fields["profile"]=prefs.descripcion()
        fields["selected"]=prefs.actual.modelo
    line=json.dumps(dict(kind=kind,text=text,**fields),ensure_ascii=True)
    with lock:
        canal.write((line+"\n").encode("ascii"))
        canal.flush()


def alternar(pausa=None):
    if pausa is None:pausa=not stop.pausa.is_set()
    if pausa:stop.pausa.set()
    else:stop.pausa.clear()
    send("paused",paused=stop.pausa.is_set())

stop.alternar=alternar

def read():
    import ctypes, msvcrt
    handle=ctypes.c_void_p(msvcrt.get_osfhandle(sys.stdin.fileno()))
    pending_bytes=ctypes.c_ulong()
    pending = b""
    while True:
        while b"\n" not in pending:
            if not ctypes.windll.kernel32.PeekNamedPipe(handle,None,0,None,ctypes.byref(pending_bytes),None):
                break
            if not pending_bytes.value:
                if stop.wait(.015):
                    return
                continue
            part=os.read(sys.stdin.fileno(),min(4096,pending_bytes.value))
            if not part:
                break
            pending+=part
        line,_,pending=pending.partition(b"\n")
        if not line or line.strip()==b"stop":
            stop.set()
            callback=stop.callback
            if callback:
                callback()
            answers.put({})
            return
        if line.strip() in (b"pause",b"resume"):
            alternar(line.strip()==b"pause")
            continue
        try:
            answers.put(json.loads(line))
        except ValueError:
            continue


def permiso(text, ruta, nivel, detalle=""):
    if stop.is_set():return False
    token=uuid.uuid4().hex
    send("action",text,token=token,route=ruta,permission=nivel,detalle=detalle,confirm=bool(detalle) or confirmar(nivel,ruta,text))
    try:
        ans=answers.get(timeout=58)
        return ans.get("token")==token and ans.get("ok") is True and not stop.is_set()
    except queue.Empty:
        return False


def ask(text,**kw):
    if stop.is_set():
        return False
    token=uuid.uuid4().hex
    send("ask",text,token=token,**kw)
    try:
        ans=answers.get(timeout=58)
        if ans.get("token")==token and not stop.is_set():
            return ans.get("selected") if kw else ans.get("ok") is True
    except queue.Empty:
        pass
    return False


def nota(text,perfil,live):
    """Una explicación opcional antes del control. Nunca se usa como entrada del ejecutor."""
    claves=("plan",perfil,"ejecutar" if live else "simular")
    if not any(prefs.actual.personalizado(k) and prefs.actual.obtener(k) for k in claves):return
    try:
        from local import preguntar
        modelo(send)
        if stop.is_set():return
        comentario=preguntar("Resume el objetivo futuro en una sola frase. No des órdenes ni afirmes haber actuado. "
            "La aplicación verificará por separado los resultados. "+("Se solicitó ejecución." if live else "Solo se simula."),
            text,limit=110,perfiles=claves)
        if not stop.is_set() and not dialog.afirmacion(comentario):send("plan",comentario)
    except (Aviso,httpx.HTTPError):
        send("status","La nota del modelo no está disponible.")
    finally:
        prefs.marcar("control")


def run(request):
    prefs.marcar("control")
    mode=request["mode"]
    live=request.get("live") is True
    if mode=="health":
        a=listo(LM+"/models",prefs.alias(prefs.actual.modelo))
        voice=Path(os.environ["LOCALAPPDATA"])/"Lumbre"/"Voz-v1"
        b=(ROOT/"voz"/"reconocer.py").is_file() and all((voice/p).is_file() for p in ("motor/Scripts/python.exe","modelo/model.bin","modelo/config.json","modelo/tokenizer.json","modelo/vocabulary.txt"))
        send("health","",model=a,voice=b,light=motor.ligero)
        return
    text=request.get("text","").strip()
    if not text or len(text)>6000:
        raise Aviso("Escribe entre 1 y 6000 caracteres.")
    nivel=request.get("permission","ask")
    if nivel not in NIVELES:nivel="ask"
    if motor.gestionar(mode,text,send):return
    try:
        if proyectos.gestionar(request,text,nivel,send,permiso,stop):return
    except (Aviso,OSError) as error:
        if not stop.is_set():
            prefs.marcar("control")
            send("result",str(error) if isinstance(error,Aviso) else "No pude guardar o leer el proyecto. Conservé los archivos existentes.")
        return
    dialogo=mode in ("chat","reply")
    detalle=tema=""
    verificadas=[]
    incidencias=[]
    pasos=[]
    if dialogo:
        if "permission" in request:
            pasos,tema,detalle=dialog.resolver(text,request,nivel)
        else:
            pasos=[Tarea("chat")]
        tarea=pasos[0]
    elif mode in ("screen","files"):
        tarea=Tarea(mode)
        if mode=="screen" and live and "permission" in request:
            propuesta=ordenar(text)
            if propuesta[0].ruta in VISIBLES | REDACTAR | {"aclarar"}:
                pasos=propuesta
                tarea=pasos[0]
    else:
        raise Aviso("Opción desconocida.")
    if tarea.ruta=="info":
        send("result",INFO)
        return
    if tarea.ruta=="aclarar":
        if tema:send("result",tarea.destino,pending=dialog.contexto(tema,nivel,mode))
        else:send("result",tarea.destino)
        return
    if tarea.ruta in VISIBLES | REDACTAR:
        if any(p.ruta in VISIBLES for p in pasos):
            if not (permiso(text,"screen",nivel,detalle) if detalle else permiso(text,"screen",nivel)):
                if not stop.is_set():send("result","Tarea cancelada antes de actuar.")
                return
            if stop.wait(.55):return
            nota(text,"web" if any(p.ruta=="sitio" for p in pasos) else "control",True)
            if stop.is_set():return
        result=ejecutar(pasos,text,send,stop,ask,mode=="reply",verificadas,incidencias)
    elif tarea.ruta=="chat":
        dato=dialog.contestar(text)
        if dato:
            if not stop.is_set():send("result",dato)
            return
        modelo(send)
        if stop.is_set():return
        send("status","Pensando en tu equipo…")
        result=(conversar if mode=="reply" else chat)(text,request.get("history",[]))
        if dialog.afirmacion(result):
            prefs.marcar("control")
            result=dialog.INFORME+" Indica la acción y el destino, por ejemplo «Busca videos de patos en YouTube»."
    else:
        # El texto actual y la interfaz son las únicas fuentes de autorización.
        # El historial, la pantalla y el plan del modelo nunca cambian el permiso.
        if dialogo:
            live=tarea.ruta!="lectura"
        nuevo="permission" in request
        if nuevo and (live or dialogo):
            if not permiso(text,tarea.ruta,nivel):
                if not stop.is_set():send("result","Tarea cancelada antes de actuar.")
                return
        if stop.is_set():return
        try:
            if tarea.ruta=="files":
                from lotes import lote
                nota(text,"descargas",live)
                if stop.wait(.6):return
                result=lote(text,live,send,stop,ask)
            else:
                if stop.wait(.5):return
                from acciones import lectura_local
                lectura=lectura_local(text)
                result=None
                if lectura:
                    from manos import lectura_breve
                    result=lectura_breve(lectura,send,stop)
                if not result and not stop.is_set():
                    from pantalla import pantalla
                    result=pantalla(text,live and not lectura,send,stop,ask)
        except Aviso as err:
            if not dialogo:raise
            result=str(err)
        except OSError:
            result="Windows no confirmó la acción. Revisa la aplicación de destino."
    if not stop.is_set():
        if dialogo and incidencias:
            prefs.marcar("control")
            send("result",result,pending=dialog.contexto(incidencias[-1],nivel,mode))
        elif dialogo and len(pasos)==1 and len(verificadas)==1:
            envio=verificadas[0]
            send("result", result,pending=dialog.contexto(("verificado",envio.consulta),nivel,mode))
        else:send("result", result)


def main():
    if "--catalogo" in sys.argv:
        send("catalogo",config=prefs.panel())
        return
    motor.activar()
    try:prefs.iniciar(prefs.cargar())
    except (OSError,ValueError):
        if "--check" not in sys.argv:raise Aviso("Revisa Preprompts. No se pudo leer tu configuración local.")
    if "--check" in sys.argv:
        import pantalla,lotes
        import manos,secuencias
        if not all((ROOT/n).is_file() for n in ("Puntero.exe","Ojos.exe","Lectura.exe")):
            raise Aviso("Falta un componente de control visible.")
        from freefall.config import load_config
        cfg=load_config("lumbre.toml")
        assert cfg.confirmations and cfg.decider=="local" and cfg.base_urls["lmstudio"]==LM
        send("check","Controlador verificado. Consulta el estado de voz por separado.")
        run({"mode":"health"})
        return
    if "--smoke" in sys.argv:
        run({"mode":"chat","text":"Responde en español cuánto es 17 más 28."})
        return
    request=json.loads(base64.b64decode(sys.stdin.buffer.readline().strip()))
    threading.Thread(target=read,daemon=True).start()
    run(request)


if __name__=="__main__":
    try:
        main()
    except Aviso as err:
        send("error",str(err))
    except httpx.TimeoutException:
        send("error","El servicio local tardó demasiado. No repetí la petición.")
    except httpx.HTTPError as err:
        send("error","El servicio local no contestó correctamente. " + type(err).__name__)
    except Exception as err:
        frames=traceback.extract_tb(err.__traceback__)
        trace=" → ".join(Path(f.filename).name+" "+str(f.lineno) for f in frames[-4:])
        send("error",f"No pude completar la tarea. {type(err).__name__} · {trace}")
        sys.exit(1)
    finally:
        cursor.close()
