"""Acciones visibles. Cada entrada exige una captura y el control real de Windows."""
import asyncio
import ctypes
import json
import re
import queue
import threading
import subprocess
import time
from contextlib import contextmanager
from ctypes import wintypes
from urllib.parse import urlsplit, parse_qs

from freefall.act.backend import make_input_backend
from freefall.act.executor import Executor
from freefall.act.interrupt import UserInputMonitor
from freefall.act.mapping import Mapping
from freefall.capture.backends import make_backend
from freefall.capture.capturer import Capturer
from freefall.capture.displays import pick_display
from freefall.clock import SessionClock
from freefall.commands import Command
from freefall.decide import get_decider
from freefall.safety import KillSwitch, SafetyGate
from indicador import cursor, Visible
from local import ROOT, Aviso
import motor

PROGRAMAS={
    "calculadora":("Calculadora",{"calculatorapp","calculator","calc"}),
    "bloc de notas":("Bloc de notas",{"notepad"}),
    "paint":("Paint",{"mspaint"}),
    "explorador de archivos":("Explorador de archivos",{"explorer"}),
    "arduino ide":("Arduino IDE",{"arduino ide"}),
    "chrome":("Google Chrome",{"chrome"}),
    "edge":("Microsoft Edge",{"msedge"}),
    "firefox":("Firefox",{"firefox"}),
    "visual studio code":("Visual Studio Code",{"code"}),
}
BROWSERS={"chrome","msedge","brave","firefox"}
u=ctypes.WinDLL("user32",use_last_error=True)
u.GetForegroundWindow.restype=wintypes.HWND
u.WindowFromPoint.argtypes=[wintypes.POINT]
u.WindowFromPoint.restype=wintypes.HWND
u.GetAncestor.argtypes=[wintypes.HWND,wintypes.UINT]
u.GetAncestor.restype=wintypes.HWND

def mirar(op, target=""):
    try:
        r=subprocess.run([str(ROOT/"Ojos.exe"),op,target],stdin=subprocess.DEVNULL,
            capture_output=True,timeout=4,creationflags=subprocess.CREATE_NO_WINDOW)
        if r.returncode==0:return json.loads(r.stdout)
    except (OSError,ValueError,subprocess.TimeoutExpired):
        pass
    raise Aviso("No pude leer los controles visibles de Windows. Detuve la tarea.")

def lectura_breve(tipo,send,stop):
    if not tipo or stop.is_set():return None
    lector=Lector()
    try:
        def observar(consulta):
            if not motor.punto(stop):raise Aviso("Lectura cancelada.")
            datos=lector("lectura",consulta)
            if datos and datos.get("blocked"):raise Aviso("La ventana tiene un campo protegido activo. Detuve la lectura.")
            return datos or {}
        send("status","Identificando la ventana activa…")
        frente=observar("titulo")
        if not frente.get("hwnd"):raise Aviso("No pude identificar una ventana activa estable.")
        if tipo=="titulo":return "Ventana al frente · "+(frente["title"] or frente["proc"])
        for consulta in ("texto","ocr"):
            send("status","Leyendo los controles de Windows…" if consulta=="texto" else "Leyendo la imagen de la ventana…")
            info=observar(consulta)
            if info and info.get("hwnd")!=frente["hwnd"]:raise Aviso("La ventana cambió. Detuve la lectura.")
            valor=info.get("text","").strip()
            if len(valor)>=16 or (valor and consulta=="ocr"):
                motor.registrar("lector","controles" if consulta=="texto" else "OCR")
                return ("Texto visible · Windows\n" if consulta=="texto" else "Texto visible · OCR\n")+valor[:1500]
        if observar("titulo").get("hwnd")!=frente["hwnd"]:raise Aviso("Cambió el destino de lectura.")
        motor.registrar("lector","visión")
        return None
    finally:lector.close()

class Lector:
    """Un solo proceso de observación por tarea sin guardar capturas ni escuchar en red."""
    def __init__(self):
        self.child=subprocess.Popen([str(ROOT/"Ojos.exe"),"--tarea"],stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
        self.respuestas=queue.Queue()
        self.thread=threading.Thread(target=self.leer,daemon=True)
        self.thread.start()

    def leer(self):
        for line in self.child.stdout:self.respuestas.put(line)
        self.respuestas.put(b"")

    def __call__(self,op,target=""):
        if any(c in target for c in "\t\n\r"):raise Aviso("Nombre de control inválido.")
        try:
            self.child.stdin.write((op+"\t"+target+"\n").encode())
            self.child.stdin.flush()
            return json.loads(self.respuestas.get(timeout=4))
        except (ValueError,queue.Empty,OSError):
            raise Aviso("El lector no respondió a tiempo. Detuve la entrada.")

    def close(self):
        try:self.child.stdin.close()
        except OSError:pass
        try:self.child.wait(timeout=.8)
        except subprocess.TimeoutExpired:
            self.child.kill()
            self.child.wait(timeout=2)
        self.thread.join(.5)
        self.child.stdout.close()

def coincide(url,valor):
    if not valor:return False
    if "://" not in valor:valor=urlsplit(url).scheme+"://"+valor
    try:
        a,b=urlsplit(url),urlsplit(valor)
        return (a.scheme==b.scheme and b.netloc.removeprefix("www.")==a.netloc.removeprefix("www.")
            and (a.path or "/")== (b.path or "/") and not b.fragment
            and parse_qs(a.query,keep_blank_values=True)==parse_qs(b.query,keep_blank_values=True))
    except ValueError:return False

def destino_final(url,valor):
    """Solo después de Enter. El buscador puede añadir metadatos de navegación."""
    if coincide(url,valor):return True
    if not valor:return False
    try:
        a=urlsplit(url)
        b=urlsplit(valor if "://" in valor else "https://"+valor)
        if (a.scheme!="https" or b.scheme!="https" or b.fragment or a.path!=b.path or
                a.netloc.removeprefix("www.")!=b.netloc.removeprefix("www.")):return False
        if a.netloc=="www.google.com" and a.path=="/search":
            extras={"ei","sei","ved","source","sourceid","sclient","sca_esv","gs_lcrp","gs_lp",
                    "oq","gs_lcp","iflsig","bih","biw","dpr","uact","ie","rlz","client","sxsrf","gs_ivs"}
        elif a.netloc=="www.youtube.com" and a.path=="/results":
            extras={"app","persist_app","feature"}
        else:return False
        requerido=parse_qs(a.query,keep_blank_values=True)
        real=parse_qs(b.query,keep_blank_values=True,strict_parsing=True,max_num_fields=36)
        return (all(real.get(c)==v for c,v in requerido.items()) and
            all(c in extras and len(real[c])==1 for c in real.keys()-requerido.keys()))
    except ValueError:return False

def visible(c):
    if c.get("x") is not None:
        p=wintypes.POINT(c["x"],c["y"])
        if u.GetAncestor(u.WindowFromPoint(p),2)!=c["hwnd"]:
            raise Aviso("Otra ventana cubrió el control. Detuve la acción.")
    if c["proc"]!="explorer" or "x" not in c:
        if u.GetForegroundWindow()!=c["hwnd"]:
            raise Aviso("La ventana cambió antes de la entrada. Detuve la acción.")

class Manos:
    @staticmethod
    def frente_inicial():
        return u.GetForegroundWindow() or 0

    def mismo_frente(self,inicial):
        self.revisar()
        if not inicial or self.frente_inicial()!=inicial:
            raise Aviso("La ventana cambió mientras preparaba el texto. No envié entradas al escritorio.")

    def __init__(self,send,stop,ask):
        self.send,self.stop,self.ask=send,stop,ask
        self.clock=SessionClock()
        self.kill=KillSwitch()
        self.preguntando=False
        self.destino=None
        self.mirar=mirar
        self.gate=SafetyGate(get_decider("local"),live=True,confirmations=True,confirm=self.confirmar)
        self.executor=Executor(Visible(make_input_backend(True),self.kill,self.revisar),self.clock,self.kill,live=True)
        self.display=pick_display()

    def revisar(self):
        if self.stop.is_set() or self.kill.stopped:
            raise Aviso("Pausé las acciones por una interrupción. No repetí el último paso.")
        if self.destino:visible(self.destino)

    async def confirmar(self,cmd,verdict):
        self.preguntando=True
        try:
            return self.ask(self.operacion+" en "+self.app+".")
        finally:
            self.preguntando=False

    def interrumpir(self,*args):
        if not self.preguntando and args[:2]==("key_down",19) and hasattr(self.stop,"alternar"):
            self.stop.alternar()
            return
        if not self.preguntando:self.kill.trigger("user")

    @contextmanager
    def sesion(self):
        self.stop.callback=lambda:self.kill.trigger("stop")
        monitor=None
        lector=None
        try:
            lector=Lector()
            self.mirar=lector
            if not cursor.iniciar():raise Aviso("El indicador del ratón no está disponible. No envié entradas.")
            monitor=UserInputMonitor(self.kill,on_user_input=self.interrumpir).start()
            if monitor.error:raise Aviso("No se pudo supervisar el teclado.")
            self.revisar()
            yield self
        finally:
            self.executor.release_all()
            if monitor:monitor.stop()
            self.stop.callback=None
            if lector:lector.close()
            cursor.close()

    def ver(self,op,target="",espera=0,aceptar=lambda _:True):
        fin=time.monotonic()+espera
        intervalo=.16 if motor.ligero else .085
        while True:
            self.revisar()
            dato=self.mirar(op,target)
            if dato and aceptar(dato):return dato
            if time.monotonic()>=fin:return None
            self.stop.wait(min(intervalo,max(0,fin-time.monotonic())))
            intervalo=min(.5 if motor.ligero else .27,intervalo*1.45)

    def accion(self,ctl,verb,args,nota,comprobar=None):
        if not motor.punto(self.stop):raise Aviso("Tarea cancelada.")
        self.app=ctl["proc"]
        self.operacion=nota
        self.send("status",nota+"…")
        self.revisar()
        visible(ctl)
        frame=Capturer(make_backend(),self.display,self.clock,max_edge=4096).capture_once()
        if frame is None:raise Aviso("Falta una captura nueva.")
        if verb=="click":
            pt=Mapping.for_frame(frame).to_shot(ctl["x"],ctl["y"])
            if not pt:raise Aviso("El control está fuera de la pantalla principal.")
            args={"x":pt[0],"y":pt[1]}
        cmd=Command(verb,args,verb+" "+json.dumps(args,ensure_ascii=False))
        async def aplicar():
            # Comunicar al protector la identidad del campo observada en la interfaz nativa.
            # Un campo dentro de la página nunca se considera barra del navegador.
            targets=[]
            if verb=="press" and args["keys"]==["return"] and ctl["proc"] in BROWSERS:
                campo=self.mirar("url")
                if not campo or not campo["focus"] or campo["hwnd"]!=ctl["hwnd"]:
                    raise Aviso("La barra perdió el foco. No pulsé Enter.")
                datos=dict(role="field",title=campo["name"],id=campo["control"])
                if campo["native"]=="omniboxviewviews" and campo["name"].lower().startswith("barra de direcciones"):
                    datos["label"]="Address and search bar"
                targets.append(datos)
            previo=await self.gate.assess(cmd,frame,nota,targets=targets,focus=targets,app=ctl["proc"])
            decision=await self.gate.finalize(cmd,previo)
            if decision.action!="allow":raise Aviso("Acción detenida antes de "+nota.lower()+".")
            self.revisar()
            if comprobar and not comprobar():raise Aviso("El control cambió antes de "+nota.lower()+". No repetí la entrada.")
            if any(u.GetAsyncKeyState(k)&0x8000 for k in (16,17,18,91,92)):
                raise Aviso("Hay una tecla modificadora presionada.")
            self.destino=ctl
            try:
                self.revisar()
                r=await self.executor.execute(cmd,frame)
                if r.error or not r.injected or r.unconfirmed:raise Aviso("Windows no confirmó la entrada. No la repetí.")
                cursor.emit(r)
            except RuntimeError as e:
                raise Aviso("La entrada se interrumpió.") from e
            finally:
                self.destino=None
        asyncio.run(aplicar())
        self.stop.wait(.22)
        self.revisar()

    def clic(self,op,target,ctl,nota):
        def confirmar():
            # Si el control desaparece brevemente, repetir solo la lectura.
            for intento in range(4):
                if intento:
                    self.stop.wait(.12)
                    self.revisar()
                    visible(ctl)
                actual=self.mirar(op,target)
                if actual:
                    return actual.get("hit",True) and all(actual[k]==ctl[k] for k in ("hwnd","x","y","proc"))
            return False
        self.accion(ctl,"click",{},nota,confirmar)

    def pulsar(self,ctl,keys,nota,prueba=None):
        self.accion(ctl,"press",{"keys":keys},nota,prueba)

    def escribir(self,ctl,text,op,nota):
        if not text or len(text)>1000 or "\0" in text:raise Aviso("El texto excede el tamaño de una entrada segura.")
        def listo():
            a=self.mirar(op)
            return a and a["hwnd"]==ctl["hwnd"] and a["focus"] and a["value"]==ctl["value"]
        self.accion(ctl,"type",{"text":text},nota,listo)

    def abrir_resultado(self,key,nombre,procs,result,abierta):
        """Verifica el inicio antes de considerar un único clic adicional."""
        consulta=",".join(sorted(procs))
        def procesos():
            datos=self.mirar("procesos",consulta)
            return set(datos["ids"]) if datos and "ids" in datos else None
        antes=procesos()
        self.clic("resultado",nombre,result,"Abrir "+nombre)
        self.send("status","Esperando a que abra "+nombre+"…")
        plazo=max(12,motor.espera_app(key))
        if key=="arduino ide":plazo=max(plazo,24)
        ok=abierta(plazo)
        if ok:return ok
        # Si apareció algún proceso o no se pudo consultar, la apertura puede
        # seguir en curso. No volver a pulsar ni alternar la ventana.
        if antes is None or antes or procesos()!=set():return None
        def mismo_resultado():
            a=self.mirar("resultado",nombre)
            return a if a and all(a.get(k)==result.get(k) for k in ("hwnd","proc","x","y")) and a.get("hit",True) else None
        if not mismo_resultado():return None
        self.stop.wait(.6)
        self.revisar()
        if procesos()!=set() or not mismo_resultado():return None
        self.send("status","El resultado sigue abierto en Buscar y no arrancó la aplicación. Reintentando una vez…")
        self.clic("resultado",nombre,result,"Reintentar abrir "+nombre)
        return abierta(plazo)

    def programa(self,key):
        self.navegador=None
        nombre,procs=PROGRAMAS[key]
        def abierta(seconds):
            return self.ver("frente",espera=seconds,aceptar=lambda a:a["proc"] in procs)
        front=abierta(0)
        if front:return front
        inicio=time.monotonic()
        button=self.ver("barra",nombre)
        ok=None
        if button:
            self.clic("barra",nombre,button,"Seleccionar "+nombre+" en la barra de tareas")
        else:
            if not self.ver("busqueda"):
                b=self.ver("barra","buscar")
                if not b:raise Aviso("No se ve Buscar en la barra de tareas. Abre "+nombre+" y vuelve a intentarlo.")
                self.clic("barra","buscar",b,"Abrir Buscar de Windows")
            field=self.ver("busqueda",espera=4)
            if not field or field["value"].strip():raise Aviso("No encontré el buscador de Windows vacío.")
            if not field["focus"]:
                self.clic("busqueda","",field,"Enfocar el buscador de Windows")
                field=self.ver("busqueda",espera=2,aceptar=lambda a:a["focus"] and not a["value"])
            if not field:raise Aviso("El buscador no recibió el foco.")
            self.escribir(field,nombre,"busqueda","Escribir "+nombre+" en Buscar")
            result=self.ver("resultado",nombre,4)
            if not result:raise Aviso("No encontré una coincidencia segura de "+nombre+" en Inicio.")
            ok=self.abrir_resultado(key,nombre,procs,result,abierta)
            if not ok:
                if not self.stop.is_set():motor.registrar(key,"sin confirmar")
                raise Aviso("No pude confirmar la apertura de "+nombre+". Evité repetir el clic sin evidencia.")
        if not ok:
            self.send("status","Esperando a que abra "+nombre+"…")
            ok=abierta(max(24 if key=="arduino ide" else 12,motor.espera_app(key)))
        if not self.stop.is_set():
            motor.registrar(key,("inicio lento" if time.monotonic()-inicio>4 else "inicio normal") if ok else "sin confirmar")
        if not ok:raise Aviso("No pude verificar que "+nombre+" quedara al frente. No repetí el clic.")
        return ok

    def navegar(self,url):
        destino=urlsplit(url)
        if destino.scheme!="https" and not (destino.scheme=="http" and destino.hostname=="127.0.0.1"):
            raise Aviso("Destino no válido.")
        front=self.ver("frente")
        anterior=getattr(self,"navegador",None)
        if anterior and (not front or front["hwnd"]!=anterior):
            raise Aviso("Cambió la ventana del navegador entre pasos. No escribí en otra ventana.")
        if not front or front["proc"] not in BROWSERS:front=self.programa("chrome")
        # Chrome anuncia primero la ventana y después los controles de perfil.
        # Mientras aparece la interfaz no enviar atajos ni escribir a ciegas.
        guest=add=barra=None
        limite=time.monotonic()+7
        while True:
            if front["proc"]=="chrome":
                guest=self.ver("invitado",aceptar=lambda a:a["hwnd"]==front["hwnd"])
                if guest:break
            add=self.ver("pestana",aceptar=lambda a:a["hwnd"]==front["hwnd"])
            if add:break
            barra=self.ver("url",aceptar=lambda a:a["hwnd"]==front["hwnd"])
            if barra:break
            if time.monotonic()>=limite:
                raise Aviso("No reconocí los controles del navegador. Si Chrome pide un perfil, elige Invitado e inténtalo de nuevo.")
            self.stop.wait(.18)
            actual=self.ver("frente")
            if not actual or actual["proc"]!=front["proc"] or actual["hwnd"]!=front["hwnd"]:raise Aviso("El navegador perdió el foco mientras se abría.")
            front=actual
        if guest:
            self.clic("invitado","",guest,"Abrir Chrome como invitado sin elegir una cuenta")
            front=self.ver("frente",espera=6,aceptar=lambda a:a["proc"]=="chrome" and a["hwnd"]!=guest["hwnd"])
            if not front:raise Aviso("No apareció la ventana de invitado.")
        h=front["hwnd"]
        def misma(a):return a["hwnd"]==h
        if not guest:
            if add:self.clic("pestana","",add,"Abrir una pestaña nueva")
            elif barra:self.pulsar(front,["control","t"],"Abrir una pestaña nueva")
            else:raise Aviso("No pude identificar una ventana del navegador con barra de direcciones.")
        field=self.ver("url",espera=4,aceptar=lambda a:misma(a) and not a["value"])
        if not field:raise Aviso("No encontré la barra vacía de la pestaña nueva. No escribí en la página.")
        self.stop.wait(.35)
        field=self.ver("url",espera=2,aceptar=lambda a:misma(a) and not a["value"] and a["hit"])
        if not field:raise Aviso("Otra ventana cubre la barra de direcciones.")
        self.clic("url","",field,"Seleccionar la barra de direcciones")
        field=self.ver("url",espera=2,aceptar=lambda a:misma(a) and a["focus"] and not a["value"])
        if not field:raise Aviso("La barra de direcciones no recibió el foco.")
        self.escribir(field,url,"url","Escribir la dirección solicitada")
        def exacta():
            a=self.mirar("url")
            return a and misma(a) and a["focus"] and coincide(url,a["value"])
        if not exacta():raise Aviso("La dirección escrita no coincide. No pulsé Enter.")
        self.pulsar(front,["return"],"Abrir "+urlsplit(url).hostname,exacta)
        def llega(a):return misma(a) and not a["focus"] and destino_final(url,a["value"])
        ok=self.ver("url",espera=6,aceptar=llega)
        if not ok:raise Aviso("Envié la dirección, pero no pude verificar el destino en el navegador.")
        self.navegador=h
        if destino.hostname=="www.youtube.com" and destino.path=="/results":
            video=self.ver("video",espera=5,aceptar=lambda a:misma(a) and a.get("video") is True)
            if not self.ver("url",aceptar=llega):
                raise Aviso("La página cambió al comprobar los resultados. No repetí la búsqueda.")
            return "video" if video else "sin_video"

    def borrador(self,key,codigo):
        if key not in ("bloc de notas","arduino ide"):raise Aviso("Editor no compatible.")
        w=self.programa(key)
        if not codigo or len(codigo)>1000 or any(ord(c)<32 and c not in "\n\t" for c in codigo):
            raise Aviso("Conservé el código en el chat. No cabe en una sola escritura verificable.")
        mismo=lambda a:a["hwnd"]==w["hwnd"]
        if not self.ver("editor",espera=5,aceptar=mismo):
            raise Aviso("El programa se abrió, pero no pude identificar su editor. Dejé el código en el chat.")
        self.pulsar(w,["control","n"],"Crear un documento nuevo")
        nuevo=self.ver("editor",espera=10,aceptar=lambda a:a["proc"]==w["proc"] and a["hwnd"]!=w["hwnd"])
        if not nuevo:raise Aviso("No pude verificar que el editor fuera nuevo. Conservé el código en el chat.")
        valor=nuevo["value"].strip()
        plantilla=key=="arduino ide" and valor.startswith("void setup()") and "void loop()" in valor
        if valor and not plantilla:
            raise Aviso("Hay contenido previo en el editor. No escribí encima.")
        self.clic("editor","",nuevo,"Enfocar el editor nuevo")
        def verificado():
            e=self.mirar("editor")
            return e and e["focus"] and e["hwnd"]==nuevo["hwnd"] and e["value"]==nuevo["value"]
        if not verificado():raise Aviso("No se pudo verificar el área de escritura.")
        if plantilla:self.pulsar(nuevo,["control","a"],"Seleccionar la plantilla nueva",verificado)
        self.escribir(nuevo,codigo,"editor","Escribir el borrador sin compilar")
        ok=self.ver("editor",espera=2,aceptar=lambda a:a["hwnd"]==nuevo["hwnd"] and
                    a["value"].replace("\r","").strip()==codigo.strip())
        if not ok:raise Aviso("El editor no confirmó el texto completo. Revisa el borrador. No repetí ni ejecuté el código.")

    def cuenta_aleatoria(self):
        import secrets
        w=self.programa("calculadora")
        def pantalla():
            a=self.ver("calcdisplay",espera=2,aceptar=lambda x:x["hwnd"]==w["hwnd"])
            if not a:raise Aviso("No pude leer la pantalla de Calculadora.")
            numeros=re.findall(r"\d+",a["value"])
            if len(numeros)!=1 or re.search(r"[-−]|menos|minus|negative",a["value"],re.I):raise Aviso("No pude verificar el número en Calculadora.")
            return int(numeros[0])
        def tecla(key):
            target=key+"Button"
            a=self.ver("calcbutton",target,2,lambda x:x["hwnd"]==w["hwnd"])
            if not a:raise Aviso("No encontré el botón de Calculadora.")
            self.clic("calcbutton",target,a,"Pulsar "+key+" en Calculadora")
        if pantalla()!=0:raise Aviso("Calculadora ya contiene una cuenta. Déjala en cero para continuar.")
        a,b=secrets.randbelow(90)+10,secrets.randbelow(90)+10
        for n in str(a):
            tecla("num"+n)
        if pantalla()!=a:raise Aviso("Calculadora no confirmó el primer número.")
        tecla("plus")
        for n in str(b):
            tecla("num"+n)
        if pantalla()!=b:raise Aviso("Calculadora no confirmó el segundo número.")
        tecla("equal")
        if pantalla()!=a+b:raise Aviso("Calculadora no confirmó el resultado.")
        return f"Verifiqué en Calculadora que {a} + {b} = {a+b}."
