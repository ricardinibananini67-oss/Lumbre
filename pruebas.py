"""Regresión sin tocar el escritorio. Ejecutar con el Python integrado en Windows."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import http.server
import io
import threading
import time
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import zipfile
import asyncio
from local import Aviso, api
import subprocess
import lotes as l
import pantalla as p
from freefall.commands import Command
from freefall.types import DisplayGeometry
from freefall.act.executor import Executor
from freefall.clock import SessionClock
from indicador import Indicador
from ver_escena import Fija

def page(*files):
    return dict(page="page0",hwnd=9,links=[dict(id=f,file=f,label=f,x=130,y=120) for f in files])

def rows(n):
    return page(*(f"datos.part{i:03}.rar" for i in range(1,n+1)))

def no(*args,**kwargs):
    pass

class Casos(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.tmp=Path(d.name)
        self.stop=threading.Event()
        self.reg=l.Registro(self.tmp/"registro.json")
        self.clicks=[]

    def click(self,page,row):
        self.clicks.append(row["file"])
        (self.tmp/row["file"]).write_bytes(row["id"].encode())

    def batch(self,pg,read=None,click=None):
        return l.procesar(pg,pg["links"],self.tmp,self.reg,self.stop,no,
           click or self.click,read or (lambda:pg),lambda path,stop:l.verificar(path))

    def test_counts(self):
        for n in [1,3,9,21,40,41,72]:
            with self.subTest(n=n):
                result,count=l.candidatos(rows(n),f"Descarga las {n} partes")
                self.assertEqual(count,n);self.assertEqual(len(result),n)
                self.assertFalse(l.evaluar(result,n))
                self.batch(rows(n))
                self.assertEqual(len(self.clicks),n)
                self.assertEqual(len(set(self.clicks)),n)

    def test_resume(self):
        self.batch(rows(21))
        self.reg=l.Registro(self.tmp/"registro.json")
        self.batch(rows(41))
        self.assertEqual(len(self.clicks),41)
        self.assertEqual(len(set(self.clicks)),41)

    def test_uncertain(self):
        with self.assertRaises(Aviso):self.batch(rows(2),read=lambda:rows(0))
        self.assertEqual(self.clicks,[])

    def test_navigation(self):
        pg=rows(1)
        with self.assertRaises(Aviso): self.batch(pg,read=lambda:{**pg,"page":"elsewhere"})
        self.assertFalse(self.clicks)

    def test_file_conflict(self):
        pg=page("informe.pdf")
        (self.tmp/"informe.pdf").write_bytes(b"%PDF-1.5")
        with self.assertRaises(Aviso): self.batch(pg)
        self.assertFalse(self.clicks)

    def test_changed_after_download(self):
        pg=rows(1)
        self.batch(pg)
        (self.tmp/self.clicks[0]).write_bytes(b"otro")
        with self.assertRaises(Aviso): self.batch(pg)
        self.assertEqual(len(self.clicks),1)

    def test_partial(self):
        (self.tmp/"item.txt.part").write_bytes(b"X")
        with self.assertRaises(Aviso): self.batch(page("item.txt"))
        self.assertFalse(self.clicks)

    def test_aborted(self):
        self.stop.set()
        with self.assertRaises(Aviso): self.batch(rows(1))
        self.assertFalse(self.clicks)

    def test_repeated_url(self):
        pg=page("a.xlsx","a.xlsx","a.pdf","b.xlsx")
        selected,count=l.candidatos(pg,"Descarga todos los Excel")
        self.assertEqual([r["file"] for r in selected],["a.xlsx","b.xlsx"])
        self.assertEqual(count,None)

    def test_same_name(self):
        pg=page("a.xlsx","A.xlsx")
        with self.assertRaises(Aviso):l.candidatos(pg,"Excel")

    def test_count_mismatch(self):
        self.assertIn("Faltan 2",l.evaluar(rows(19)["links"],21))
        self.assertIn("Sobran 2",l.evaluar(rows(23)["links"],21))

    def test_word_counts(self):
        for word,n in [("una",1),("dos",2),("siete",7),("dieciséis",16),("veinte",20)]:
            self.assertEqual(l.candidatos(rows(2),"Descarga "+word+" partes")[1],n)
        with self.assertRaises(Aviso):l.candidatos(rows(3),"Descarga 0 archivos")

    def test_target_name(self):
        items,n=l.candidatos(page("datos.xlsx","misdatos.xlsx","datos.xlsx.exe","datos.csv"),"Descarga datos.xlsx")
        self.assertEqual([r["file"] for r in items],["datos.xlsx"])
        items,n=l.candidatos(rows(21),"Descarga datos.part001.rar")
        self.assertEqual([r["file"] for r in items],["datos.part001.rar"])

    def test_exclusion(self):
        with self.assertRaises(Aviso):l.candidatos(rows(10),"Todos excepto el primero")

    def test_reject_unverified_save(self):
        c=p.Control()
        file=self.tmp/"datos.txt"
        file.write_text("original")
        before=p.firma(file)
        c.observar(Command("type",{"text":"ABC"},"type ABC"),(1,2),"datos.txt")
        c.observar(Command("press",{"keys":["control","s"]},"press control+s"),(1,2),"*datos.txt")
        c.confirmar_titulo((1,2),"datos.txt")
        self.assertFalse(c.confirmar_archivo(file,before,"guarda"))
        file.write_text("ABC ABC")
        self.assertFalse(c.confirmar_archivo(file,before,"guarda"))
        file.write_text("ABC")
        self.assertTrue(c.confirmar_archivo(file,before,"guarda"))
        self.assertFalse(c.confirmar_archivo(file,before,"guarda y cierra"))

    def test_dry_no_click(self):
        with patch.object(l,"leer",return_value=rows(41)),patch.object(l,"pulsar") as post:
            def reject(*args,**kwargs):return False
            self.assertIn("41",l.lote("Descarga las 41 partes",False,no,self.stop,reject))
            with self.assertRaises(Aviso):l.lote("Descarga las 41 partes",True,no,self.stop,reject)
            post.assert_not_called()

    def test_missing(self):
        sub=rows(6)["links"]
        del sub[3]
        self.assertIn("parte 4",l.evaluar(sub,None))
        self.assertIn("parte 2",l.evaluar(page("data.7z.001","data.7z.003")["links"],None))
        self.assertIn("parte 2",l.evaluar(page("lote.001","lote.003")["links"],None))

    def test_filter(self):
        pg=page("precios.xlsx","PRECIOS.csv","precios.xls","precios.pdf","costos.xlsx")
        selected,n=l.candidatos(pg,'Descarga los .xlsx que contienen "precios"')
        self.assertEqual([r["file"] for r in selected],["precios.xlsx"])
        selected,n=l.candidatos(pg,"Descarga todos los PDF visibles.")
        self.assertEqual([r["file"] for r in selected],["precios.pdf"])

    def test_unsafe(self):
        for n in ("../a.txt","C:local.pdf","NUL.pdf","x.bat","x.exe","x.lnk","x.pdf.exe","x\u202Eydd.pdf",".env.txt","\\x.json"):
            with self.subTest(n=n):
                self.assertFalse(l.valido(n))

    def test_bad_content(self):
        for i in (b"",b"<html>Fallo",b"no es xlsx"):
            f=self.tmp/"error.xlsx"
            f.write_bytes(i)
            self.assertIsNone(l.verificar(f))

    def test_unverified_does_not_succeed(self):
        for status in ("max_turns","timeout","stopped","stuck","no_effect","error","unverified"):
            with self.subTest(status=status):
                c=p.Control()
                c.resultado=SimpleNamespace(status=status,summary="listo")
                with self.assertRaises(Aviso):p.informe(c,True,"escribe")
        c.resultado.status="done"
        with self.assertRaises(Aviso):p.informe(c,True,"abre la ventana")

    def test_save(self):
        c=p.Control()
        c.resultado=SimpleNamespace(status="done",summary="listo")
        c.observar(Command("press",{"keys":["ctrl","s"]},"press ctrl+s"),(1,7),"*prueba.txt")
        c.confirmar_titulo((1,8),"prueba.txt")
        with self.assertRaises(Aviso): p.informe(c,True,"guarda")
        c.confirmar_titulo((1,7),"prueba.txt")
        self.assertIn("editor",p.informe(c,True,"guarda"))
        self.assertIn("cambió en disco",p.informe(c,True,"guarda",True))

    def test_single_action(self):
        c=p.Control()
        cl=Command("click",{"x":100,"y":108},"click 100 108")
        typ=Command("type",{"text":"Lumbre"},"type Lumbre")
        self.assertTrue(c.reservar(1,cl,SimpleNamespace(seq=1)))
        self.assertFalse(c.reservar(1,typ,SimpleNamespace(seq=2)))
        self.assertFalse(c.reservar(2,typ,SimpleNamespace(seq=1)))
        self.assertTrue(c.reservar(2,typ,SimpleNamespace(seq=2)))
        self.assertTrue(c.veto(typ,None))
        self.assertFalse(c.veto(typ,(1,2)))
        c.observar(typ,(1,2),"prueba")
        self.assertTrue(c.veto(typ,(1,2)))
        self.assertFalse(c.veto(typ,(2,3)))

    def test_no_history(self):
        mem=p.Memoria("does-not-exist")
        self.assertFalse(mem.on_disk);mem.close()

    def test_indicator(self):
        ind=Indicador()
        for injected,error,unconfirmed in [(False,None,False),(True,"error",False),(True,None,True)]:
            ind.emit(SimpleNamespace(injected=injected,error=error,unconfirmed=unconfirmed))
        self.assertIsNone(ind.child)

    def test_voice_pause(self):
        # El detector se instala en el entorno de voz, separado del controlador.
        voz=Path(__file__).resolve().parent/"voz"
        import os
        motor_voz=Path(os.environ["LOCALAPPDATA"])/"Lumbre"/"Voz-v1"/"motor"/"Scripts"/"python.exe"
        if not motor_voz.is_file():self.skipTest("Voz opcional. Ejecuta Preparar voz.bat para probarla.")
        subprocess.run([str(motor_voz),"-I","-B","-c","""
import os,sys,numpy as np
sys.path.insert(0,os.getcwd())
from reconocer import Pausa
vad=Pausa()
for _ in range(90):assert vad.push(bytes(640),-90) is None
class Voz:
    def run(self,_,values):
        return np.array([float(values["input"][0,-1]!=0)]),values["h"],values["c"]
vad.session=Voz()
for _ in range(14):assert vad.push(b"x"*640,-18) is None
assert vad.active
for i in range(1,80):
    if vad.push(bytes(640),-90):break
assert 75<=i<=77,i
"""],cwd=voz,timeout=25,check=True)
    
    def test_gate_and_dispatch_isolated(self):
        # Backend sintético. Se prueban la barrera real y la secuencia de eventos sin llamar a SendInput.
        events=[]
        pg=page("inventario.xlsx")
        with patch("freefall.act.backend.make_input_backend",return_value=SimpleNamespace(post=events.append)), \
             patch("freefall.act.interrupt.UserInputMonitor") as hook, \
             patch("freefall.capture.backends.make_backend",return_value=Fija()), \
             patch("freefall.capture.displays.pick_display",return_value=DisplayGeometry(1,0,0,900,560,1)), \
             patch.object(l,"leer",return_value=pg),patch.object(l,"ctypes") as apiwin,patch.object(l.cursor,"emit") as emit:
            apiwin.windll.user32.GetForegroundWindow.return_value=9
            hook.return_value.start.return_value.error=None
            l.pulsar(pg,pg["links"][0],self.stop)
            self.assertEqual([ev.kind for ev in events],["mouse_move","mouse_down","mouse_up"])
            emit.assert_called_once()

    def test_http_local(self):
        # Transferencia real por bucle local, sin abrir un navegador ni consultar Internet.
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,"w") as z:
            z.writestr("xl/workbook.xml","<workbook/>")
        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Length",str(len(buf.getvalue())))
                self.end_headers()
                self.wfile.write(buf.getvalue())
            def log_message(self,*args):pass
        with http.server.ThreadingHTTPServer(("127.0.0.1",0),Handler) as serv:
            threading.Thread(target=serv.serve_forever,daemon=True).start()
            try:
                def transfer(pg,row):
                    with api() as client:
                        body=client.get("http://127.0.0.1:"+str(serv.server_port)+"/"+row["file"]).raise_for_status().content
                    path=self.tmp/row["file"]
                    part=path.with_suffix(".xlsx.crdownload")
                    part.write_bytes(body)
                    part.rename(path)
                pg=page("ventas.xlsx","compras.xlsx")
                ans=l.procesar(pg,pg["links"],self.tmp,self.reg,self.stop,no,transfer,lambda:pg)
                self.assertIn("2 de 2",ans)
            finally:
                serv.shutdown()

if __name__=="__main__":
    unittest.main(verbosity=2)
