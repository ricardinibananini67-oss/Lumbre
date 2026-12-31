import sys,os,json,tempfile,time,re,subprocess,threading
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parents[1]))
import local,perfiles as pf,secuencias as sec
from acciones import simple
def quiet(*a,**kw):pass
def meter():
    p=subprocess.Popen(['nvidia-smi','--query-gpu=memory.used','--format=csv,noheader,nounits','-lms','400'],stdout=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW)
    def read():
        for l in p.stdout:
            if l.strip().isdigit():mem.append(int(l))
    threading.Thread(target=read,daemon=True).start()
    return p
mem=[]
models=list(pf.catalogo())
assert len(models)==3
previous=[p['modelKey'] for p in pf.inventario('ps') if p['identifier']==pf.alias(p['modelKey'])]
assert previous==[pf.VISION]
calls=[
('guia','Crea una guía para aprender Arduino y abre tutoriales en Google y YouTube'),
('codigo','Abre Arduino IDE y escribe un programa que haga parpadear LED_BUILTIN cada 500 ms. Guarda el ejemplo sin compilar ni cargar.')]
def write(data):
    with (D/('base.jsonl' if 'base' in sys.argv else 'modelos.jsonl')).open('a',encoding='utf8') as f:print(json.dumps(data,ensure_ascii=False),file=f)
    print(json.dumps({k:v for k,v in data.items() if k not in ('text','raw','modelo')}),flush=True)
m=meter()
try:
 with tempfile.TemporaryDirectory(prefix='Lumbre-cambio-') as tmp:
    archivo=Path(tmp)/'perfil.json'
    markers=['cedro','abeto','pino']
    def setkey(k):
        archivo.write_text(json.dumps(dict(version=1,nombre='Lumbre',modelo=models[k],perfiles={key:{'chat':'Responde solo con la palabra '+markers[ix]+'.'} for ix,key in enumerate(models)})),encoding='utf8')
    setkey(0)
    for k,key in enumerate(models):
        tic=time.monotonic()
        pf.iniciar(pf.cargar(archivo))
        assert pf.actual.modelo==key
        local.modelo(quiet)
        if 'base' in sys.argv:
            pf.iniciar(pf.Config(key))
        time.sleep(.55)
        print('carga',k,round(time.monotonic()-tic,2),mem[-1:],flush=True)
        for i in range(5):
            for tipo,texto in calls:
                inicio=time.monotonic()
                j=max(0,len(mem)-1)
                obj=dict(k=k,i=i,modelo=key,tipo=tipo)
                try:
                    steps=sec.ordenar(texto)
                    obj['rutas']=[x.ruta for x in steps]
                    obj['urls']=[sec.direccion(x) for x in steps if x.ruta=='sitio']
                    if steps[0].ruta!=tipo:raise RuntimeError('ruta incorrecta')
                    txt=sec.redactar(steps[0],texto,quiet)
                    t=simple(txt)
                    obj['text']=txt
                    if tipo=='guia':
                        obj['tema']='arduino' in t
                        obj['ejercicio']=any(x in t for x in ('ejercicio','practica','reto','actividad','proyecto'))
                        obj['validacion']=any(x in t for x in ('verifica','comprueba','comproba','observa','confirma','asegur','evalu','valid','prueba'))
                        obj['completa']=len(txt)>250 and len(obj['urls'])==2 and obj['tema'] and obj['ejercicio'] and obj['validacion']
                    else:
                        obj['completa']=all(re.search(a,txt) for a in [r'void\s+setup\s*\(',r'void\s+loop\s*\(',r'LED_BUILTIN',r'500',r'HIGH',r'LOW',r'digitalWrite']) and len(txt)<=1000 and txt.count('{')==txt.count('}')
                        obj['longitud']=len(txt)
                except Exception as e: obj['error']=str(e)[:130]
                obj['ms']=round((time.monotonic()-inicio)*1000)
                obj['mib']=max(mem[j:] or [0])
                write(obj)
        # Cambia el archivo de configuración entre dos inferencias del mismo proceso.
        # Un turno en curso conserva su modelo y el siguiente debe recoger la selección nueva.
        if 'base' in sys.argv:
            setkey((k+1)%3)
            continue
        before=local.chat('Indica tu palabra de prueba.',[])
        setkey((k+1)%3)
        after=local.chat('Indica tu palabra de prueba.',[])
        ok=all(markers[k] in a.lower() for a in (before,after)) and pf.actual.modelo==key and pf.cargar(archivo).modelo!=key
        write(dict(k=k,tipo='cambio',ok=ok,antes=before[:40],durante=after[:40]))
finally:
    pf.iniciar(pf.Config(previous[0]))
    local.modelo(quiet)
    print('restaurado',pf.actual.modelo,local.chat('Indica tu palabra de prueba.',[])[:24] if False else local.listo(local.LM+'/models',pf.alias(previous[0])),flush=True)
    m.terminate()
    m.wait(timeout=4)
