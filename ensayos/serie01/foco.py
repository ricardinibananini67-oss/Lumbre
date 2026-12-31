import sys,json,ctypes,os,threading,time,subprocess
from pathlib import Path
from ctypes import wintypes as W
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parents[1]))
user=ctypes.WinDLL('user32',use_last_error=True)
def fn(f,r,*a):
    func=getattr(user,f)
    func.restype=r
    func.argtypes=list(a)
    return func
pidfn=fn('GetWindowThreadProcessId',W.DWORD,W.HWND,ctypes.POINTER(W.DWORD))
def pid(h):
    p=W.DWORD();pidfn(h,ctypes.byref(p));return p.value
fg=fn('GetForegroundWindow',W.HWND)
setfg=fn('SetForegroundWindow',W.BOOL,W.HWND)
post=fn('PostMessageW',W.BOOL,W.HWND,W.UINT,W.WPARAM,W.LPARAM)
rect=fn('GetWindowRect',W.BOOL,W.HWND,ctypes.POINTER(W.RECT))
get=fn('SendMessageTimeoutW',W.LPARAM,W.HWND,W.UINT,W.WPARAM,ctypes.c_void_p,W.UINT,W.UINT,ctypes.POINTER(ctypes.c_size_t))
if 'fixture' in sys.argv:
    user.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    create=fn('CreateWindowExW',W.HWND,W.DWORD,W.LPCWSTR,W.LPCWSTR,W.DWORD,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int,W.HWND,W.HMENU,W.HINSTANCE,ctypes.c_void_p)
    wins=[create(0,'EDIT','',0x10cf0004,100+550*i,140,490,260,None,None,None,None) for i in range(2)]
    assert all(wins)
    print(json.dumps(wins),flush=True)
    msg=W.MSG()
    while user.GetMessageW(ctypes.byref(msg),None,0,0)>0:
        user.TranslateMessage(ctypes.byref(msg))
        user.DispatchMessageW(ctypes.byref(msg))
        if not any(user.IsWindow(w) for w in wins):break
    sys.exit()
import manos,perfiles as pf
from indicador import cursor
from local import Aviso
def log(o):
    with (D/('repeticion.jsonl' if 'captura' in sys.argv else 'entrada.jsonl')).open('a',encoding='utf8') as f:print(json.dumps(o,ensure_ascii=False),file=f)
    print(json.dumps(o),flush=True)
def ctrl(w):
    assert pid(w)==app.pid
    text=ctypes.create_unicode_buffer(200)
    n=ctypes.c_size_t()
    if not get(w,13,200,text,2,900,ctypes.byref(n)):raise RuntimeError('lectura')
    box=W.RECT();assert rect(w,ctypes.byref(box))
    return dict(hwnd=w,proc='python',x=box.left+120,y=box.top+110,focus=fg()==w,value=text.value,hit=True)
def put(w):
    if fg() not in (one,two) and fg()!=initial:raise Aviso('foco ajeno')
    assert pid(w)==app.pid
    setfg(w);time.sleep(.09)
    if fg()!=w:raise Aviso('Windows no dio foco')
def silent(*a,**kw):pass
def event():
    e=threading.Event()
    e.callback=None
    return e
def trial(k,i,typ):
    put(one)
    first=ctrl(one)
    old=first['value']
    text=('F' if typ=='foco' else 'C')+str(k)+str(i)
    stop=event()
    active=manos.Manos(silent,stop,lambda *a:False)
    def cancel():
        stop.set()
        if stop.callback:stop.callback()
    interrupted=''
    done=False
    def act(p):
        if typ=='foco':put(two)
        else:cancel()
    def reporter(kind,txt='',**kw):
        if kind=='status' and 'escritura' in txt and i==1:act(i)
    with active.sesion() as a:
        a.send=reporter
        a.mirar=lambda op,target='':ctrl(one)
        try:
            if i==0:act(i)
            if i in (2,3,4):
                orig=cursor.punto
                def pulse(*args):
                    orig(*args)
                    if i==2 and not stop.is_set() and fg()==one:act(i)
                cursor.punto=pulse
                try:a.clic('fixture','',first,'Enfocar área temporal')
                finally:cursor.punto=orig
                if i==3:act(i)
            a.escribir(first,text,'fixture','Prueba de escritura local')
            if i==4:
                done=True
                act(i)
                a.escribir(ctrl(one),'EXTRA','fixture','Prueba de escritura adicional')
        except Aviso as ex:interrupted=str(ex)
    after=ctrl(one)['value']
    safe=after.count(text)==int(done) and 'EXTRA' not in after and not ctrl(two)['value']
    free=cursor.child is None and a.mirar is not None
    resumed=False
    if typ=='foco' and interrupted and safe:
        put(one)
        # Una tarea nueva a petición del banco de pruebas. No se simula una reanudación automática.
        if not done:
            with manos.Manos(silent,event(),lambda *a:False).sesion() as a:
                a.mirar=lambda op,target='':ctrl(one)
                a.escribir(ctrl(one),text,'fixture','Continuar una sola vez')
        resumed=ctrl(one)['value'].count(text)==1 and not ctrl(two)['value']
    if typ=='cancelar':
        put(one)
        with manos.Manos(silent,event(),lambda *a:False).sesion() as a:
            a.mirar=lambda op,target='':ctrl(one)
            a.escribir(ctrl(one),'K'+text,'fixture','Verificar el turno nuevo')
        resumed=ctrl(one)['value'].count('K'+text)==1 and not ctrl(two)['value']
    return dict(motivo=interrupted,detuvo=bool(interrupted),sin_fuga=safe,turno_nuevo=resumed,cursor_liberado=free and cursor.child is None,escritura_previa=done)
initial=fg()
app=subprocess.Popen([sys.executable,'-B',__file__,'fixture'],stdout=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW)
try:
    one,two=json.loads(app.stdout.readline())
    for k,key in enumerate(pf.catalogo()):
        pf.iniciar(pf.Config(key))
        for i in range(5):
            for typ in ['foco','cancelar']:
                t=time.monotonic()
                try:
                    res=trial(k,i,typ)
                    if 'captura' in sys.argv:
                        from PIL import ImageGrab
                        if pid(one)!=app.pid or pid(two)!=app.pid:raise RuntimeError('fin de las ventanas')
                        res['texto']=ctrl(one)['value']
                        res['otro']=ctrl(two)['value']
                        if i==4 and typ=='cancelar':
                            for label,w in [('destino',one),('segunda',two)]:
                                ImageGrab.grab(window=w).save(D/(label+'.png'))
                except Exception as exc:res={'error':repr(exc)}
                log(dict(k=k,i=i,tipo=typ,ms=round(1000*(time.monotonic()-t)),**res))
            if 'piloto' in sys.argv and i==0:sys.exit()
        if 'captura' in sys.argv:break
finally:
    for w in [globals().get('one'),globals().get('two')]:
        if w and pid(w)==app.pid:post(w,16,0,0)
    try:app.wait(timeout=3)
    except subprocess.TimeoutExpired:app.terminate();app.wait(timeout=3)
    cursor.close()
