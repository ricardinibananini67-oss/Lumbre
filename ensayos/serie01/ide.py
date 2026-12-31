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

import re
sys.path.insert(0,str(D))
from limite import Group
from PIL import ImageGrab
from local import Aviso
exe=Path(os.environ['LOCALAPPDATA'])/'Programs/arduino-ide/Arduino IDE.exe'
user.GetWindowTextW.argtypes=[wintypes.HWND,wintypes.LPWSTR,ctypes.c_int]
user.GetWindowRect.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.RECT)]
def title(h):
    txt=ctypes.create_unicode_buffer(300)
    user.GetWindowTextW(h,txt,len(txt))
    return txt.value
def running():
    out=subprocess.run(['tasklist.exe','/FI','IMAGENAME eq Arduino IDE.exe','/FO','csv','/NH'],capture_output=True,timeout=8,creationflags=subprocess.CREATE_NO_WINDOW)
    assert out.returncode==0
    return b'arduino ide.exe' in out.stdout.lower()
def check(s):
    s=re.sub(r'//[^\n]*','',s)
    return s.count('{')==s.count('}')==2 and re.findall(r'delay\s*\(\s*(.*?)\s*\)\s*;',s)==['500','500'] and all(x in s for x in ['setup','loop','OUTPUT','HIGH','LOW','LED_BUILTIN'])
def run():
    if running():raise Aviso('Ya existe Arduino IDE abierto. No tocar.')
    codes=[x for x in map(json.loads,(D/'base.jsonl').read_text('utf8').splitlines()) if x['tipo']=='codigo']
    assert len(codes)==15
    progress=D/'arduino.jsonl'
    done={(e['k'],e['i']) for e in map(json.loads,progress.read_text('utf8').splitlines())} if progress.exists() else set()
    codes=[x for x in codes if (x['k'],x['i']) not in done]
    if not codes:return
    group=Group()
    folder=temp()
    tag='LumbreEnsayo'+folder.name[-6:].replace('-','x')
    seed=folder/tag/(tag+'.ino')
    seed.parent.mkdir()
    seed.write_text('void setup() {}\nvoid loop() {}\n',encoding='utf8')
    initial=seed.read_bytes()
    env=dict(os.environ)
    for key,d in dict(THEIA_CONFIG_DIR='home/.arduinoIDE',ARDUINO_DIRECTORIES_USER='sketches',ARDUINO_DIRECTORIES_DATA='datos',ARDUINO_DIRECTORIES_DOWNLOADS='descargas',HOME='home',USERPROFILE='home',TEMP='temp',TMP='temp',APPDATA='home/AppData/Roaming',LOCALAPPDATA='home/AppData/Local').items():
        (folder/d).mkdir(exist_ok=True,parents=True)
        env[key]=str(folder/d)
    for d in ['Documents','OneDrive/Documents','Documentos','AppData/Local/Arduino15','AppData/Roaming']:
        (folder/'home'/d).mkdir(parents=True,exist_ok=True)
    for d in ():
        src=Path(os.environ['LOCALAPPDATA'])/'Arduino15'/d
        if src.is_file():shutil.copyfile(src,folder/'datos'/d)
    cfg=folder/'home/.arduinoIDE/arduino-cli.yaml'
    cfg.write_text('directories:\n  data: '+(folder/'datos').as_posix()+'\n  user: '+(folder/'sketches').as_posix()+'\n  downloads: '+(folder/'descargas').as_posix()+'\n','utf8')
    env['ARDUINO_UPDATER_ENABLE_NOTIFICATION']='false'
    env['ARDUINO_METRICS_ENABLED']='false'
    for proxy in ('HTTP_PROXY','HTTPS_PROXY','ALL_PROXY','http_proxy','https_proxy','all_proxy'):
        env[proxy]='http://127.0.0.1:1'
    (folder/'home/.arduinoIDE'/'settings.json').write_text(json.dumps({'arduino.checkForUpdates':False,'arduino.autoSave':False,'arduino.language.log':False}),encoding='utf8')
    proc=None
    try:
        proc=subprocess.Popen([str(exe),'--user-data-dir='+str(folder/'perfil'),'--force-renderer-accessibility',str(seed)],cwd=folder,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        group.add(proc)
        deadline=time.monotonic()+36
        root=None
        while time.monotonic()<deadline and proc.poll() is None:
            h=user.GetForegroundWindow()
            if pid(h)==proc.pid and tag.casefold() in title(h).casefold():
                root=h
                break
            time.sleep(.35)
        if not root:
            print('No se pudo confirmar la apertura del sketch temporal',flush=True)
            return
        print('IDE temporal confirmado',flush=True)
        time.sleep(8)
        if pid(root)==proc.pid and user.GetForegroundWindow()==root:
            box=wintypes.RECT()
            if user.GetWindowRect(root,ctypes.byref(box)):
                ImageGrab.grab(bbox=(box.left+25,box.top+42,min(box.right-10,box.left+850),min(box.bottom-70,box.top+540))).save(D/'editor.png')
        for ex in codes:
            k,i,code=ex['k'],ex['i'],ex['text']
            perfiles.iniciar(perfiles.Config(ex['modelo']))
            ok=check(code)
            ts=time.monotonic()
            entries=[]
            status=dict(k=k,i=i,estatico=ok)
            for _ in range(15):
                h=user.GetForegroundWindow()
                if h==root and pid(root)==proc.pid and tag.casefold() in title(root).casefold():break
                if not h or pid(h)!=proc.pid:break
                if tag.casefold() in title(h).casefold():root=h;break
                time.sleep(.2)
            if user.GetForegroundWindow()!=root or pid(root)!=proc.pid or tag.casefold() not in title(root).casefold():
                print('Foco perdido',bool(h and pid(h)==proc.pid),proc.poll(),flush=True)
                break
            before=set(ventanas(proc.pid))
            stop=threading.Event()
            def on(*args,**kw):pass
            def limit(*a):return False
            try:
                with manos.Manos(on,stop,limit).sesion() as a:
                    orig=a.revisar
                    action=a.accion
                    def guard():
                        h=user.GetForegroundWindow()
                        if proc.poll()!=None or pid(h)!=proc.pid:raise Aviso('El IDE temporal ha perdido el foco')
                        if h==root and tag.casefold() not in title(h).casefold():raise Aviso('Cambió el proyecto temporal')
                        if h!=root and not title(h).casefold().startswith('sketch_'):raise Aviso('No es un sketch vacío creado por la prueba')
                        orig()
                    def step(ctl,v,args,note,*tail):
                        guard()
                        h=ctl['hwnd']
                        assert ctl['proc']=='arduino ide' and pid(h)==proc.pid
                        if h==root:
                            if v!='press' or args.get('keys')!=['control','n']:raise Aviso('Se protegió la plantilla original')
                        else:
                            assert h not in before and 'press' in entries
                            if v=='press':assert args['keys']==['control','a']
                            elif v=='type':
                                if not ok:raise Aviso('Prueba detenida antes de escribir un borrador con errores')
                                assert args['text']==code
                            elif v!='click':raise Aviso('Paso inesperado')
                        action(ctl,v,args,note,*tail)
                        entries.append(v)
                    a.revisar=guard
                    a.accion=step
                    def program(key):
                        guard()
                        assert key=='arduino ide'
                        w=a.ver('frente')
                        assert w['hwnd']==root and w['proc']=='arduino ide'
                        return w
                    a.programa=program
                    a.borrador('arduino ide',code)
                    status['editor']=True
            except Exception as e:status['aviso']=str(e)[:175] or type(e).__name__
            status['guardado']=any(q.read_text('utf8',errors='replace').strip()==code.strip() for q in folder.rglob('*.ino') if q!=seed)
            status['original']=seed.read_bytes()==initial
            log('arduino',dict(**status,entradas=entries,ms=round((time.monotonic()-ts)*1000)))
            if not status['original']:break
            for h in set(ventanas(proc.pid))-before:
                if pid(h)==proc.pid and title(h).casefold().startswith('sketch_') and 'arduino ide' in title(h).casefold():user.PostMessageW(h,16,0,0)
            if entries:time.sleep(1.4)
            if 'piloto' in sys.argv:break
    finally:
        if proc:cerrar(proc)
        group.close()
        time.sleep(1.3)
        rm(folder)
        print('carpeta eliminada',not folder.exists(),flush=True)
if __name__=='__main__':run()
