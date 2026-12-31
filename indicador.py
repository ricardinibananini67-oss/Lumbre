"""Canal de dibujo por tarea. Lee la posición al comenzar un movimiento y no sigue al usuario."""
import atexit
import os
from pathlib import Path
import subprocess
import ctypes
from ctypes import wintypes
import threading
import time
from dataclasses import replace


class Indicador:
    def __init__(self):
        self.child = None

    def emit(self, result):
        if not result.injected or result.error or result.unconfirmed:
            return
        pointer = [ev for ev in result.events if ev.kind in {
            "mouse_down", "mouse_up", "mouse_move", "mouse_drag", "scroll"
        } and ev.x is not None and ev.y is not None]
        if not pointer:
            return
        last = pointer[-1]
        clicked = int(any(e.kind == "mouse_down" for e in pointer))
        self.punto(last.x,last.y,clicked)

    def iniciar(self):
        try:
            if self.child is None or self.child.poll() is not None:
                self.child = subprocess.Popen(
                    [str(Path(__file__).with_name("Puntero.exe")),str(os.getpid())],
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
                listo=threading.Event()
                def esperar(child):
                    try:
                        if child.stdout.readline().strip()==b"OK":listo.set()
                    except (ValueError,OSError):pass
                threading.Thread(target=esperar,args=(self.child,),daemon=True).start()
                if not listo.wait(5):self.close()
            return self.child is not None
        except (OSError, ValueError):
            self.close()
            return False

    def punto(self,x,y,clicked=0):
        try:
            if not self.iniciar():return
            self.child.stdin.write(f"{round(x)} {round(y)} {clicked}\n".encode("ascii"))
            self.child.stdin.flush()
        except (OSError, ValueError):
            self.close()

    def close(self):
        child, self.child = self.child, None
        if child is None:
            return
        try:
            child.stdin.close()
        except OSError:
            pass
        try:
            child.wait(timeout=1.5)
        except subprocess.TimeoutExpired:
            child.terminate()
            child.wait(timeout=2)
        finally:
            child.stdout.close()


cursor = Indicador()
atexit.register(cursor.close)


class Visible:
    """Trayectoria real entre posiciones. Nunca sigue al usuario fuera de una acción."""
    def __init__(self, backend, kill, revisar=None):
        self.backend=backend
        self.kill=kill
        self.revisar=revisar

    def __getattr__(self, key):
        return getattr(self.backend,key)

    def comprobar(self):
        if self.kill.stopped:raise RuntimeError("Interrupción")
        if self.revisar:self.revisar()

    def post(self,ev):
        if ev.kind in ("key_up","mouse_up"):
            return self.backend.post(ev)
        self.comprobar()
        if ev.kind=="mouse_move" and ev.x is not None and ev.y is not None:
            p=wintypes.POINT()
            if not cursor.iniciar():raise RuntimeError("Puntero no disponible")
            if ctypes.windll.user32.GetCursorPos(ctypes.byref(p)):
                for i in range(1,12):
                    self.comprobar()
                    t=i/12
                    f=t*t*(3-2*t)
                    x,y=round(p.x+(ev.x-p.x)*f),round(p.y+(ev.y-p.y)*f)
                    self.backend.post(replace(ev,x=x,y=y))
                    cursor.punto(x,y)
                    time.sleep(.03)
        self.comprobar()
        self.backend.post(ev)
        if ev.kind in ("mouse_move","mouse_down","mouse_drag") and ev.x is not None:
            cursor.punto(ev.x,ev.y,int(ev.kind=="mouse_down"))
