"""El motor usa una escena sintética y entrada en memoria, no el escritorio de Windows."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import threading
import tempfile
from unittest.mock import patch
from types import SimpleNamespace
from PIL import Image,ImageDraw,ImageFont
from freefall.types import DisplayGeometry
from pantalla import pantalla,Aviso
from indicador import cursor
import lumbre


class Editor:
    name="ensayo"
    def __init__(self,path):
        self.txt=""
        self.focus=False
        self.path=path
        self.dirty=False
        self.events=[]

    def post(self,e):
        self.events.append((e.kind,e.text or e.key or ""))
        if e.kind=="mouse_down":
            self.focus=40<=e.x<=860 and 120<=e.y<=480
        if self.focus and e.kind=="unicode":
            self.txt+=e.text
            self.dirty=True
        if self.focus and e.kind=="key_down" and e.key=="s" and any(("key_down",k) in self.events[-3:] for k in ("ctrl","control")):
            self.path.write_text(self.txt,encoding="utf-8")
            self.dirty=False

    def grab(self,*args):
        im=Image.new("RGB",(900,560),"#ECEEF3")
        d=ImageDraw.Draw(im)
        font=ImageFont.truetype("segoeui.ttf",25)
        d.text((40,20),("*" if self.dirty else "")+"prueba.txt - Bloc de notas",font=font,fill="#171820")
        d.text((40,67),"Archivo     Editar     Ver               Guardar (Ctrl+S)",font=font,fill="#171820")
        d.rectangle([40,120,860,480],fill="white",outline="#0377D1" if self.focus else "#B2B3BB",width=4)
        d.text((60,151),self.txt+("|" if self.focus else ""),font=font,fill="#13151D")
        d.text((40,505),"Cambios sin guardar" if self.dirty else "Guardado",fill="#141820",font=font)
        return im
    def close(self):pass


def test():
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"prueba.txt"
        path.write_text("")
        editor=Editor(path)
        app=SimpleNamespace(front_window=lambda:(1,2),front_pid=lambda:2,window_at=lambda *x:(1,2),
                window_title=lambda *x:("*" if editor.dirty else "")+"prueba.txt - Bloc de notas",
                window_alive=lambda *x:True,app_name=lambda *_:"Bloc de notas",
                bundle_id=lambda *_:"notepad.exe",transient_front=lambda:None)
        def log(*args):print(*args,file=sys.__stdout__,flush=True)
        display=DisplayGeometry(1,0,0,900,560,1)
        with patch("freefall.act.backend.make_input_backend",return_value=editor), \
             patch("freefall.act.backend.live_backend",side_effect=AssertionError("no OS events")), \
             patch("freefall.act.interrupt.UserInputMonitor") as hook, \
             patch("freefall.capture.backends.make_backend",return_value=editor), \
             patch("freefall.act.focus.make_front_app",return_value=app), \
             patch("freefall.capture.displays.pick_display",return_value=display), \
             patch.object(cursor,"emit"), \
             patch("freefall.capture.displays.cursor_position",return_value=(250,250)):
            monitor=hook.return_value.start.return_value
            monitor.error=None
            monitor.idle_for.return_value=99
            text=f'Haz clic en el área blanca del Bloc de notas visible, escribe exactamente Lumbre sin comillas una vez y guarda con Ctrl+S. El archivo abierto es "{path}".'
            results=[]
            def recibir(kind,valor="",**kw):
                if kind=="action":
                    assert kw["route"]=="screen" and kw["permission"]=="full"
                    assert not kw["confirm"] and valor==text
                    lumbre.answers.put(dict(token=kw["token"],ok=True))
                elif kind=="ask":
                    lumbre.answers.put(dict(token=kw["token"],ok=False))
                else:
                    log(kind,valor)
                    if kind=="result":results.append(valor)
            with patch.object(lumbre,"send",side_effect=recibir):
                lumbre.run(dict(mode="reply",text=text,permission="full",live=False))
            assert len(results)==1
            answer=results[0]
            log(editor.events,repr(path.read_text()))
            assert path.read_text()=="Lumbre" and not editor.dirty and editor.txt=="Lumbre"
            assert editor.events[-1][0]=="key_up" and "Verifiqué" in answer

if __name__=="__main__":test()
