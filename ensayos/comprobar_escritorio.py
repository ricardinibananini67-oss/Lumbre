"""Prueba manual de integración. Solo ventanas de prueba, con ratón y teclado reales."""
from pathlib import Path
import sys, subprocess, threading, time, ctypes, json
from urllib.parse import urlencode
from unittest.mock import patch
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/"ensayos"/"serie01"))
import web, manos, secuencias, lumbre, perfiles
from local import Aviso
from acciones import Tarea
from pruebas_orden_compuesta import TEXTO

def report(kind,text="",**kw):
    if kind!="level": print(kind,text,flush=True)

def calculadora():
    if subprocess.run(["tasklist","/FI","IMAGENAME eq CalculatorApp.exe","/NH"],capture_output=True).stdout.lower().find(b"calculatorapp.exe")>=0:
        raise Aviso("Calculadora ya está abierta, prueba omitida.")
    subprocess.Popen(["calc.exe"])
    for _ in range(45):
        time.sleep(.15)
        w=manos.mirar("frente")
        if w and w["proc"] in manos.PROGRAMAS["calculadora"][1]:return w
    raise Aviso("No apareció la calculadora de prueba.")

def main(modo):
    hits=[]
    largo=modo in ("guia","breve")
    class Pagina(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path!="/favicon.ico":hits.append(self.path)
            body=b"<html><title>Prueba Lumbre</title><body>Prueba local. Listo.</body></html>"
            self.send_response(200)
            self.send_header('Content-Type','text/html')
            self.send_header('Content-Length',str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        def log_message(self,*args): pass
    server=ThreadingHTTPServer(("127.0.0.1",0),Pagina)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    calc=None
    browser=None
    perfil=web.temp()
    reales=[]
    try:
        if modo!="calc":
            browser=web.browser(perfil,False)
            for intento in range(450):
                if web.pid(web.user.GetForegroundWindow())==browser.pid:break
                if intento==20:print("Esperando el foco de Chrome temporal",web.ventanas(browser.pid),flush=True)
                time.sleep(.1)
            if web.pid(web.user.GetForegroundWindow())!=browser.pid:raise Aviso("Chrome de pruebas no está al frente.")
        def url(p):
            from acciones import direccion
            real=direccion(p)
            if modo in ("web","patos"):return real
            return "http://127.0.0.1:"+str(server.server_port)+"/"+p.destino+"?"+urlencode({"q":p.consulta})
        texto="Te lo perdono, abre YouTube en Google y busca videos de patos." if modo=="patos" else TEXTO
        if largo:
            perfiles.iniciar(perfiles.cargar())
            tema,foto,extra=("origami","grullas","papel para origami") if modo=="guia" else ("python","robots","ejemplos de bucles")
            texto=(f"Haz una guía sobre {tema}, busca tutoriales en Google y YouTube, después busca imágenes de {foto}, luego busca en Google {extra} y al final haz una cuenta aleatoria en la calculadora"
                if modo=="guia" else f"Guía de {tema}, busca tutoriales en Google y YouTube, luego imágenes de {foto} y luego busca en Google {extra} y al final haz una suma al azar en la calculadora")
            if modo=="breve":texto="Haz una "+texto
        plan=[Tarea("cuenta","calculadora","aleatoria")] if modo=="calc" else secuencias.ordenar(texto)
        if modo!="calc":
            previsto=[Tarea("sitio","youtube","patos")] if modo=="patos" else [Tarea("sitio","youtube","miedo"),Tarea("sitio","imagenes","perros"),Tarea("cuenta","calculadora","aleatoria")]
            if largo:
                previsto=[Tarea("guia",tema),Tarea("sitio","google","tutorial "+tema),Tarea("sitio","youtube","tutorial "+tema),
                    Tarea("sitio","imagenes",foto),Tarea("sitio","google",extra),Tarea("cuenta","calculadora","aleatoria")]
            assert plan==previsto, plan
        def abrir(_,key):
            nonlocal calc
            assert key=="calculadora" and not calc
            calc=calculadora()
            print("display",manos.mirar("calcdisplay"),"button",manos.mirar("calcbutton","num1Button"))
            return calc
        original=manos.Manos.accion
        def aplicar(self,ctl,verb,args,nota,*mas):
            if calc:assert ctl["hwnd"]==calc["hwnd"] and verb=="click"
            else:
                assert web.pid(ctl["hwnd"])==browser.pid and ctl["proc"]=="chrome"
                if verb=="type":assert args["text"] in [url(p) for p in plan if p.ruta=="sitio"]
                if verb=="press":assert args["keys"] in (["control","t"],["return"])
            original(self,ctl,verb,args,nota,*mas)
            reales.append(verb)
        with patch.object(manos.Manos,"programa",abrir),patch.object(manos.Manos,"accion",aplicar),patch.object(secuencias,"direccion",url):
            if largo:
                salida=[]
                def mensaje(kind,txt="",**kw):
                    if kind=="action":
                        assert kw["route"]=="screen" and txt==texto and not kw["confirm"]
                        lumbre.answers.put(dict(token=kw["token"],ok=True))
                    elif kind=="result":salida.append(txt)
                    else:report(kind,txt)
                with patch.object(lumbre,"send",mensaje),patch.object(lumbre,"ask",return_value=False):
                    lumbre.run(dict(mode="chat",text=texto,permission="full",pending="",history=[]))
                assert len(salida)==1
                result=salida[0]
                assert tema in result.split("Verifiqué")[0].lower() and len(result.split("Verifiqué")[0])>100,result
                assert hits==["/"+p.destino+"?"+urlencode({"q":p.consulta}) for p in previsto if p.ruta=="sitio"],(hits,result)
            else:result=secuencias.ejecutar(plan,texto,report,threading.Event(),lambda *_:False)
            print("RESULTADO",result,"ENTRADAS",reales,"HTTP local",hits)
            if modo=="local":assert hits==["/youtube?q=miedo","/imagenes?q=perros"]
            if modo!="patos":assert "Verifiqué en Calculadora" in result
            else:assert "Verifiqué" in result and reales.count("type")==1
    finally:
        if calc and web.user.IsWindow(calc["hwnd"]):
            web.user.PostMessageW(calc["hwnd"],16,0,0)
        if browser:web.cerrar(browser)
        web.rm(perfil)
        server.shutdown()
        server.server_close()
        print("Perfil temporal retirado",not perfil.exists())
if __name__=="__main__":
    if sys.argv[1:] not in (["calc"],["local"],["web"],["patos"],["guia"],["breve"]):raise SystemExit("Indica calc, local, web, patos, guia o breve")
    main(sys.argv[1])
