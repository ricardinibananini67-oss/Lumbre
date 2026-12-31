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

import lotes
from acciones import Tarea,simple,direccion
from local import Aviso
from PIL import ImageGrab
chrome=Path(os.environ['ProgramFiles'])/'Google/Chrome/Application/chrome.exe'
models=list(perfiles.catalogo())
def browser(folder,selector):
    options=['--profile-picker'] if selector else ['--guest','--new-window','about:blank']
    return subprocess.Popen([str(chrome),'--user-data-dir='+str(folder),'--disable-background-networking','--no-default-browser-check','--no-first-run','--disable-sync','--force-renderer-accessibility',*options],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
def witness(proc,topic):
    end=time.monotonic()+5
    result={}
    while time.monotonic()<end:
        if pid(user.GetForegroundWindow())!=proc.pid:raise Aviso('foco fuera de la prueba')
        time.sleep(.6)
        r=subprocess.run([str(D/'observa.exe'),str(proc.pid)],creationflags=subprocess.CREATE_NO_WINDOW,capture_output=True,timeout=5)
        flags=int(r.stdout.strip()) if r.returncode==0 else 0
        result['ocr']=flags
        if flags&8:
            (D/'detener.web').write_text('Se requiere intervención humana',encoding='utf8')
            raise Aviso('Comprobación humana en la página')
        if 'arduino' not in topic and flags&1:break
        try:
            current=lotes.leer()
            if pid(current['hwnd'])!=proc.pid:raise Aviso('foco ajeno')
            relevant=[a for a in current['links'] if any(w in simple(a['label']) for w in topic) and a['file'] in ('watch','shorts')]
            if 'arduino' in topic and not relevant:
                relevant=[a for a in current['links'] if 'arduino' in simple(a['label']) and a['file'] not in ('results','search','') and len(a['label'])>16]
            result.update(enlaces=len(current['links']),coincidencias=len(relevant),videos=sum(a['file']=='watch' for a in relevant))
            if relevant:break
        except Aviso:result=dict(lectura=False)
    return result
def test(k,i,tutorial=False):
    perfiles.iniciar(perfiles.Config(models[k]))
    folder=temp()
    proc=None
    obs=[]
    t=time.monotonic()
    counts=[]
    mode='selector' if i==2 else 'inicio' if i in (0,3) else 'abierto'
    datos=dict(k=k,i=i,modo=mode,tipo='tutorial' if tutorial else 'youtube')
    phrase=['Abre YouTube y busca patata.','Busca patata en YouTube.','Quiero que busques patata en YouTube.','Sí, abriste Google. Quiero que busques patata en YouTube.','Abre YouTube, busca patata.'][i]
    plan=secuencias.ordenar('Crea una guía para aprender Arduino y abre tutoriales en Google y YouTube' if tutorial else phrase)
    urls=[direccion(p) for p in plan if p.ruta=='sitio']
    def report(typ,text='',**kw):pass
    def open_new():
        nonlocal proc
        assert proc==None
        proc=browser(folder,mode=='selector')
        for _ in range(75):
            if pid(user.GetForegroundWindow())==proc.pid:break
            time.sleep(.1)
        if pid(user.GetForegroundWindow())!=proc.pid:raise Aviso('Sin foco al abrir Chrome de pruebas')
    try:
        if mode!='inicio':open_new()
        assert urls==(['https://www.google.com/search?q=tutorial+arduino','https://www.youtube.com/results?search_query=tutorial+arduino'] if tutorial else ['https://www.youtube.com/results?search_query=patata'])
        stop=threading.Event()
        engine=manos.Manos(report,stop,lambda *_:False)
        with engine.sesion() as a:
            orig=a.revisar
            origAct=a.accion
            def verify():
                if proc and (proc.poll()!=None or pid(user.GetForegroundWindow())!=proc.pid):raise Aviso('Foco externo, acción detenida')
                orig()
            def start(key):
                if proc!=None or key!='chrome':raise Aviso('Protección de ventana')
                open_new()
                return a.ver('frente',espera=3,aceptar=lambda x:x['proc']=='chrome' and pid(x['hwnd'])==proc.pid)
            def act(ctl,verb,args,nota,*more):
                assert pid(ctl['hwnd'])==proc.pid and ctl['proc']=='chrome'
                if verb=='type':assert args['text'] in urls
                if verb=='press':assert args['keys'] in (['control','t'],['return'])
                origAct(ctl,verb,args,nota,*more)
                counts.append(verb)
                if 'invitado' in nota:datos['invitado']=True
            a.programa=start
            a.accion=act
            a.revisar=verify
            if mode=='inicio':start('chrome')
            for url in urls:
                page={'sitio':urlsplit(url).hostname}
                obs.append(page)
                try:
                    a.navegar(url)
                    page['direccion']=True
                    page.update(witness(proc,['arduino'] if tutorial else ['patata','papa ',"papas "]))
                except Exception as e:
                    page['error']=str(e)[:125]
                    raise
                finally:
                    if proc and proc.poll()==None and pid(user.GetForegroundWindow())==proc.pid and (i==0 and k==0 or not page.get('coincidencias') and not (D/('revision-'+page['sitio']+'.png')).exists()):
                        h=user.GetForegroundWindow()
                        label=('revision-' if not page.get('coincidencias') else 'prueba-'+datos['tipo']+'-')
                        bounds=wintypes.RECT()
                        if pid(h)==proc.pid and user.GetWindowRect(wintypes.HWND(h),ctypes.byref(bounds)):
                            snap=ImageGrab.grab(bbox=(bounds.left+12,bounds.top+85,bounds.right-19,min(bounds.bottom-65,bounds.top+690)))
                            if user.GetForegroundWindow()==h:snap.save(D/(label+page['sitio']+'.png'))
    except Exception as e:datos['error']=type(e).__name__+' '+str(e)[:120]
    finally:
        datos.update(paginas=obs,entradas=counts,ms=round(1000*(time.monotonic()-t)))
        if proc:cerrar(proc)
        rm(folder)
        datos['limpio']=not folder.exists()
        log('web' if 'piloto' not in sys.argv else 'piloto',datos)
if __name__=='__main__':
    if 'piloto' in sys.argv:test(0,0);test(0,0,True)
    else:
        prev=[json.loads(x) for x in (D/'web.jsonl').read_text('utf8').splitlines()] if (D/'web.jsonl').exists() else []
        done={(o['k'],o['i'],o['tipo']) for o in prev}
        for k in range(3):
            for i in range(5):
                if 'omitir' in sys.argv and k==0 and i==0:continue
                if (D/'detener.web').exists():sys.exit()
                if 'youtube' in sys.argv and (k,i,'youtube') not in done:test(k,i)
                if (D/'detener.web').exists():sys.exit()
                if 'tutorial' in sys.argv and (k,i,'tutorial') not in done:test(k,i,True)
