"""Prueba manual local. Envía un clic y una letra solo al campo efímero de este proceso."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import asyncio,ctypes as c,time,io
from ctypes import wintypes as w
from freefall.act.backend import make_input_backend
from freefall.act.executor import Executor
from freefall.act.interrupt import UserInputMonitor
from freefall.commands import Command
from freefall.types import Frame,DisplayGeometry
from freefall.clock import SessionClock
from freefall.decide import get_decider
from freefall.safety import KillSwitch,SafetyGate
from indicador import cursor
from PIL import ImageGrab

u=c.WinDLL("user32",use_last_error=True)
def func(name,ret,*args):
    f=getattr(u,name)
    f.restype=ret;f.argtypes=list(args)
    return f
create=func("CreateWindowExW",w.HWND,w.DWORD,w.LPCWSTR,w.LPCWSTR,w.DWORD,c.c_int,c.c_int,c.c_int,c.c_int,w.HWND,w.HMENU,w.HINSTANCE,w.LPVOID)
front=func("GetForegroundWindow",w.HWND)
focus=func("GetFocus",w.HWND)
under=func("WindowFromPoint",w.HWND,w.POINT)
destroy=func("DestroyWindow",w.BOOL,w.HWND)
read=func("GetWindowTextW",c.c_int,w.HWND,w.LPWSTR,c.c_int)
message=func("SendMessageW",c.c_ssize_t,w.HWND,c.c_uint,w.WPARAM,w.LPARAM)
def pump():
    m=w.MSG()
    while u.PeekMessageW(c.byref(m),None,0,0,1):
        if m.message==18:raise RuntimeError("Cierre solicitado")
        u.TranslateMessage(c.byref(m))
        u.DispatchMessageW(c.byref(m))
def point():
    pos=w.POINT()
    if not u.GetCursorPos(c.byref(pos)):raise RuntimeError("Posición desconocida")
    return pos.x,pos.y

async def main():
    backend=make_input_backend(True)
    clock=SessionClock()
    kill=KillSwitch()
    gate=SafetyGate(get_decider("local"),live=True,confirmations=True)
    x,y=u.GetSystemMetrics(0)//2,u.GetSystemMetrics(1)//2
    original=point()
    left,top=x-210,y-82
    field=create(0x88,"EDIT","Lumbre - prueba local de entrada",0x90800004,left,top,420,164,None,None,None,None)
    if not field:raise RuntimeError("No se pudo crear la ventana de prueba")
    monitor=None
    def comprobar():
        pump()
        if kill.stopped or front()!=field or focus()!=field or under(w.POINT(x,y))!=field:
            raise RuntimeError("Prueba detenida por cambio de foco o intervención.")
        if any(u.GetAsyncKeyState(key)&0x8000 for key in (16,17,18,91,92)):
            raise RuntimeError("Tecla modificadora activa.")
    class SoloPrueba:
        def post(self,ev):
            if ev.kind=="mouse_up":
                backend.post(ev)
                return
            comprobar()
            if ev.kind=="mouse_down" and max(abs(a-b) for a,b in zip(point(),(x,y)))>2:
                raise RuntimeError("El puntero cambió de posición")
            if ev.kind not in ("mouse_move","mouse_down","unicode") or (ev.kind=="unicode" and ev.text!="L"):
                raise RuntimeError("Evento fuera de la prueba")
            backend.post(ev)
    exe=Executor(SoloPrueba(),clock,kill,live=True)
    try:
        pump()
        monitor=UserInputMonitor(kill,on_user_input=lambda *_:kill.trigger("input")).start()
        if monitor.error:raise RuntimeError("Supervisión no disponible")
        await asyncio.sleep(.4)
        comprobar()
        geo=DisplayGeometry(1,left,top,420,164,1)
        for seq,cmd in enumerate((Command("click",{"x":210,"y":82},"click 210 82"),
                                  Command("type",{"text":"L"},'type "L"')),1):
            comprobar()
            im=ImageGrab.grab(bbox=(left,top,left+420,top+164))
            buf=io.BytesIO();im.save(buf,format="JPEG")
            frame=Frame(buf.getvalue(),420,164,clock.now(),seq=seq,display=geo)
            verdict=await gate.check(cmd,frame,"Campo local de prueba de Lumbre, un clic y una letra L")
            if verdict.action!="allow":raise RuntimeError("La protección detuvo la prueba")
            comprobar()
            res=await exe.execute(cmd,frame)
            if not res.injected or res.error:raise RuntimeError("Entrada sin confirmar")
            cursor.emit(res)
            await asyncio.sleep(.12)
            comprobar()
            if seq==1:
                print("Cursor dentro del campo",point(),flush=True)
                message(field,0x00B1,0,-1)
        buf=c.create_unicode_buffer(80)
        if read(field,buf,80)!=1 or buf.value!="L":raise RuntimeError("No llegó la letra")
        print("Letra comprobada en el campo de prueba",flush=True)
        for _ in range(20):
            pump()
            if kill.stopped:break
            await asyncio.sleep(.06)
    finally:
        exe.release_all()
        if monitor:monitor.stop()
        if not kill.stopped and front()==field and max(abs(a-b) for a,b in zip(point(),(x,y)))<=2:
            u.SetCursorPos(*original)
        destroy(field)
        cursor.close()
if __name__=="__main__":asyncio.run(main())
