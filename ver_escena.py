"""Prueba local de visión con imagen fija, sin captura del escritorio ni entrada real."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import threading
from unittest.mock import patch
from PIL import Image,ImageDraw,ImageFont
from freefall.types import DisplayGeometry
from pantalla import pantalla

class Fija:
    name="local-test"
    def grab(self,*args):
        im=Image.new("RGB",(900,560),"#17181C")
        d=ImageDraw.Draw(im)
        d.rounded_rectangle([40,60,850,280],18,fill="#2A2830")
        d.text((76,118),"Taller de ventanas",font=ImageFont.truetype("segoeui.ttf",44))
        d.text((76,185),"PEDIDO  427",fill="#FF9955",font=ImageFont.truetype("segoeui.ttf",50))
        return im
    def close(self):
        pass
if __name__=="__main__":
    def log(*args):
        print(*args,file=sys.__stdout__)
    display=DisplayGeometry(1,0,0,900,560,1)
    with patch("freefall.capture.backends.make_backend",return_value=Fija()), \
         patch("freefall.capture.displays.pick_display",return_value=display), \
         patch("freefall.capture.displays.cursor_position",return_value=(0,0)):
        text="¿Qué número de pedido aparece en pantalla? Contesta en español."
        result=pantalla(text,False,log,threading.Event(),lambda *_:False,["Leer el número del pedido"])
        log(result)
        assert "427" in result
