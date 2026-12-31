from pathlib import Path
import sys,json,time,tempfile,threading,os,hashlib
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parents[1]))
import perfiles as p, lotes as l, secuencias as s, local
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.request import build_opener,ProxyHandler
from urllib.parse import urlsplit
models=list(p.catalogo())
def write(o):
    with (D/'lotes_voz.jsonl').open('a',encoding='utf8') as f:print(json.dumps(o,ensure_ascii=False),file=f)
    print(json.dumps(o),flush=True)
def data(name):return (name+' lote local\n').encode()*200
class Site(BaseHTTPRequestHandler):
    def do_GET(self):
        name=urlsplit(self.path).path[1:]
        data0=data(name)
        self.send_response(200)
        self.send_header('Content-Length',str(len(data0)))
        self.end_headers()
        self.wfile.write(data0)
    def log_message(self,*a):pass
serv=ThreadingHTTPServer(('127.0.0.1',0),Site)
threading.Thread(target=serv.serve_forever,daemon=True).start()
base='http://127.0.0.1:'+str(serv.server_port)+'/'
client=build_opener(ProxyHandler({}))
def batch(n,i):
    rows=[dict(id=str(j),file='serie.7z.'+str(j).zfill(3)) for j in range(1,n+1)]
    missing=n//2+1
    small=rows[:missing-1]+rows[missing:]
    page={'links':small+[rows[0]],'page':base}
    q='Descarga las '+str(n)+' partes'
    files,num=l.candidatos(page,q)
    assert len(files)==n-1 and num==n
    issue=l.evaluar(files,num)
    found=l.evaluar(files,None)
    assert 'Faltan 1 ' in issue and str(missing) in found
    page['links']=rows+[rows[0],rows[-1]]
    files,num=l.candidatos(page,q)
    assert len(files)==n and not l.evaluar(files,num)
    stop=threading.Event()
    calls=[]
    with tempfile.TemporaryDirectory(prefix='Lumbre-Lotes-') as td:
        dest=Path(td)
        part=dest/rows[missing-1]['file']
        aux=Path(str(part)+'.crdownload')
        reg=dest/'registro.json'
        def click(_,item):
            file=dest/item['file']
            calls.append(file.name)
            with client.open(base+file.name,timeout=3) as response:
                if file==part and calls.count(part.name)==1:
                    aux.write_bytes(response.read(30))
                    stop.set()
                else:file.write_bytes(response.read())
        def wait(path,ev):
            if path==part and ev.is_set():return l.esperar(path,ev,2)
            digest=l.verificar(path)
            assert digest==hashlib.sha256(data(path.name)).hexdigest()
            return digest
        def run():return l.procesar(page,files,dest,l.Registro(reg),stop,lambda *a,**kw:None,click,lambda:page,wait)
        try:run();raise ValueError('aceptó parcial')
        except l.Aviso as e:assert 'detenido' in str(e)
        stop.clear()
        try:run();raise ValueError('duplicó parcial')
        except l.Aviso as e:assert 'parcial' in str(e)
        assert len(calls)==missing
        # El navegador de prueba descarta el temporal cancelado, no el registro.
        aux.unlink()
        result=run()
        assert result.startswith(f'{n} de {n} ') and len(calls)==n+1
        assert all((dest/r['file']).read_bytes()==data(r['file']) and calls.count(r['file'])==(2 if r['file']==part.name else 1) for r in rows)
        assert len(l.Registro(reg).items)==n
        return dict(n=n,estado='verificado',mensajes=[issue,found],incompleto=missing,duplicados=0,reintentos=1)
try:
 for v in [json.loads(x) for x in (D/'voz.jsonl').read_text('utf8').splitlines()]:
    k,i=v['k'],v['i']
    p.iniciar(p.Config(models[k]))
    plan=s.ordenar(v['text'])
    write(dict(k=k,i=i,tipo='voz',ruta=plan[0].ruta,consulta=plan[0].consulta,correcta=plan==[s.Tarea('sitio','youtube','patata al horno')]))
    t=time.monotonic()
    try:res=batch([3,7,12,21,41][i],i)
    except Exception as e:res={'error':repr(e)}
    write(dict(k=k,i=i,tipo='lote',ms=round((time.monotonic()-t)*1000),**res))
finally:
    serv.shutdown();serv.server_close()
