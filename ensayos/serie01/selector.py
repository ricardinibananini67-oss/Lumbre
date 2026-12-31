import sys,json
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parents[1]))
import tempfile,subprocess,time,threading,ctypes,os,shutil
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit
from unittest.mock import patch
import lumbre,manos,secuencias,perfiles
from ctypes import wintypes
user=manos.u
user.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)]
user.PostMessageW.argtypes=[wintypes.HWND,wintypes.UINT,wintypes.WPARAM,wintypes.LPARAM]
def pid(h):
    proc=wintypes.DWORD()
    user.GetWindowThreadProcessId(h,ctypes.byref(proc))
    return proc.value
def ventanas(n):
    ids=[]
    @ctypes.WINFUNCTYPE(wintypes.BOOL,wintypes.HWND,wintypes.LPARAM)
    def each(h,param):
        if pid(h)==n and user.IsWindowVisible(h):ids.append(h)
        return True
    user.EnumWindows(each,0)
    return ids

def rm(path):
    assert path.parent==Path(tempfile.gettempdir()).resolve() and path.name.startswith('Lumbre-serie-') and not path.is_symlink() and not os.path.isjunction(path)
    for i in range(16):
        try:shutil.rmtree(path);return
        except OSError:time.sleep(.25)
    print('carpeta pendiente',path,flush=True)
def cerrar(proc):
    if proc.poll() is None:
        for h in ventanas(proc.pid):
            if pid(h)==proc.pid:user.PostMessageW(h,16,0,0)
        try:proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.terminate();proc.wait(timeout=4)
def log(name,o):
    with (D/(name+'.jsonl')).open('a',encoding='utf8') as f:print(json.dumps(o,ensure_ascii=False),file=f)
    print(json.dumps(o),flush=True)
def temp():return Path(tempfile.mkdtemp(prefix='Lumbre-serie-')).resolve()

from local import Aviso
from PIL import ImageGrab
chrome=Path(os.environ['ProgramFiles'])/'Google/Chrome/Application/chrome.exe'
folder=temp()
proc=None
visits=[]
class Pages(BaseHTTPRequestHandler):
    def do_GET(self):
        visits.append(self.path)
        self.send_response(200)
        self.send_header('Content-Type','text/html')
        self.end_headers()
        self.wfile.write(b'<title>Lumbre</title>Visitante confirmado')
    def log_message(self,*a):pass
server=ThreadingHTTPServer(('127.0.0.1',0),Pages)
threading.Thread(target=server.serve_forever,daemon=True).start()
info={}
for i,key in enumerate(['Default','Profile 1']):
    (folder/key).mkdir()
    row=dict(name='Ensayo '+str(i+1),avatar_icon='chrome://theme/IDR_PROFILE_AVATAR_'+str(i),active_time=time.time(),is_using_default_name=False,is_using_default_avatar=True)
    (folder/key/'Preferences').write_text(json.dumps({'profile':dict(name=row['name'],avatar_index=i)}),'utf8')
    info[key]=row
(folder/'Local State').write_text(json.dumps(dict(profile=dict(last_used='Default',show_picker_on_startup=True,profiles_order=list(info),info_cache=info))),'utf8')
obs={'invitado':False,'visitas':0}
try:
    proc=subprocess.Popen([str(chrome),'--user-data-dir='+str(folder),'--disable-background-networking','--no-default-browser-check','--no-first-run','--disable-sync','--force-renderer-accessibility'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    def check():
        if proc.poll()!=None or pid(user.GetForegroundWindow())!=proc.pid:raise Aviso('Foco fuera de la prueba')
    for _ in range(60):
        if pid(user.GetForegroundWindow())==proc.pid:break
        time.sleep(.12)
    check()
    time.sleep(1.35)
    check()
    box=wintypes.RECT()
    h=user.GetForegroundWindow()
    if user.GetWindowRect(wintypes.HWND(h),ctypes.byref(box)):
        snap=ImageGrab.grab(bbox=(box.left+10,box.top+58,box.right-10,box.bottom-12))
        check()
        snap.save(D/'selector.png')
    with manos.Manos(lambda *a:None,threading.Event(),lambda *a:False).sesion() as a:
        guest=a.ver('invitado',espera=2)
        if not guest:raise Aviso('No se detectó el botón de invitado')
        obs['invitado']=True
        real=a.accion
        def guard(ctl,v,args,*more):
            check()
            assert pid(ctl['hwnd'])==proc.pid
            if v=='type':assert args['text']==url
            if v=='press':assert args['keys']==['return']
            real(ctl,v,args,*more)
        a.accion=guard
        a.programa=lambda key:(_ for _ in ()).throw(Aviso('No abrir otro perfil'))
        url='http://127.0.0.1:'+str(server.server_port)+'/prueba'
        a.navegar(url)
        obs['visitas']=visits.count('/prueba')
except Exception as ex:obs['error']=str(ex)[:140]
finally:
    if proc:cerrar(proc)
    server.shutdown()
    server.server_close()
    rm(folder)
    log('selector',obs)
