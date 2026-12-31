import csv,statistics,json,sys,re
from pathlib import Path
D=Path(__file__).resolve().parent
def data(stem):return [json.loads(x) for x in (D/(stem+'.jsonl')).read_text('utf-8-sig').splitlines()]
def find(lst,t,k,i):
    items=[x for x in lst if x['tipo']==t and x['k']==k and x['i']==i]
    assert len(items)==1
    return items[0]
def valid(s):
    s=re.sub(r'//[^\n]*','',s)
    return s.count('{')==s.count('}')==2 and re.findall(r'delay\s*\(\s*(.*?)\s*\)\s*;',s)==['500','500'] and all(x in s for x in ['setup','loop','OUTPUT','HIGH','LOW','LED_BUILTIN'])
models=['Qwen3 VL 4B','Qwen2.5 Coder 7B','Qwen3 8B modificado']
base=data('base')
voice=data('voz')
vl=data('lotes_voz')
entradas=data('entrada')
web=data('web')
ard=data('arduino') if (D/'arduino.jsonl').exists() else []
def median(lst):
    return round(statistics.median(x['ms'] for x in lst)/1000,2)
for k,name in enumerate(models):
    g=[x for x in base if x['k']==k and x['tipo']=='guia']
    c=[x for x in base if x['k']==k and x['tipo']=='codigo']
    print(name,median(g),median(c),sum(valid(x['text']) for x in c),max(x['mib'] for x in g+c),sum(x['completa'] for x in g))
print('Web',len(web),'direcciones simples',sum(x['tipo']=='youtube' and x['paginas'] and x['paginas'][0].get('direccion',False) or 0 for x in web),'doble verificada',sum(len(x['paginas'])==2 and all(z.get('direccion') for z in x['paginas']) for x in web))
print('vistas por OCR',sum(x['tipo']=='youtube' and x['paginas'] and x['paginas'][0].get('ocr',0)&1 or 0 for x in web))
print('ventanas limpias',sum(x['limpio'] for x in web),'sketches',len(ard))
if len(ard)!=15 or len(web)!=30:sys.exit(0)
rows=[]
for k,name in enumerate(models):
    for i in range(5):
        def row(prueba,estado,detalle,ms,mod=None,entrada=None,rep=None):
            rows.append([len(rows)+1,prueba,k+1,i+1,estado,detalle,name if mod else 'Control común',mod['ms'] if mod else '',mod['mib'] if mod else '',ms,entrada if entrada!=None else '',rep if rep!=None else ''])
        yt=find(web,'youtube',k,i)
        pg=yt['paginas'][0] if yt['paginas'] else {}
        writes=yt['entradas'].count('type')
        seen=pg.get('ocr',0)&1 or pg.get('videos') or k==i==0
        row('YouTube','Dirección verificada' if pg.get('direccion') and writes==1 else 'Interrumpida',('Resultado visible por verificación externa' if seen else 'Falta comprobar resultados') if pg.get('direccion') else yt.get('error','Destino sin verificar'),yt['ms'],entrada=writes,rep=max(writes-1,0))
        audio=next(o for o in voice if o['k']==k and o['i']==i)
        v=find(vl,'voz',k,i)
        row('Corrección oral','Correcta' if v['correcta'] else 'Consulta incorrecta','Texto de búsqueda previsto por Lumbre – '+v['consulta'],audio['ms'])
        g=find(base,'guia',k,i)
        tut=find(web,'tutorial',k,i)
        count=sum(bool(u.get('direccion')) for u in tut['paginas'])
        writes=tut['entradas'].count('type')
        row('Guía y tutoriales','Dos búsquedas' if count==2 else 'Interrumpida','Falta validar ambos recursos' if count==2 else tut.get('error','Destino sin verificar'),tut['ms'],g,writes,max(0,writes-len(tut['paginas'])))
        f=find(entradas,'foco',k,i)
        row('Cambio de foco','Detuvo la entrada' if f.get('detuvo') and f.get('sin_fuga') else 'Revisar', 'Reinicio explícito sin duplicar' if f.get('turno_nuevo') else 'Reinicio no confirmado',f['ms'])
        ex=find(base,'codigo',k,i)
        ide=next(o for o in ard if o['k']==k and o['i']==i)
        row('Arduino IDE','Guardado' if ide.get('guardado') else 'Sin guardar',('Dos pausas correctas. ' if valid(ex['text']) else 'Segunda pausa inválida. ')+ide.get('aviso','Editor verificado' if ide.get('editor') else 'Falta verificación'),ide['ms'],ex,ide['entradas'].count('type'))
        b=find(vl,'lote',k,i)
        row('Descarga local','Verificada' if b.get('estado')=='verificado' else 'Revisar',str(b['n'])+' partes. Reanudada después de retirar el parcial de prueba',b['ms'],rep=b['duplicados'])
        c=find(entradas,'cancelar',k,i)
        row('Cancelación','Detuvo la entrada' if c.get('detuvo') and c.get('sin_fuga') else 'Revisar', 'Turno siguiente verificado' if c.get('turno_nuevo') else 'Marca del siguiente turno ambigua',c['ms'])
assert len(rows)==105
with (D/'Intentos.csv').open('w',newline='',encoding='utf-8-sig') as f:
    w=csv.writer(f)
    w.writerow(['Núm.','Prueba','Grupo','Intento','Estado','Detalle','Generación de texto','Generación ms','Pico de GPU total MiB durante generación','Duración de la fase probada ms','Escrituras de tarea o direcciones','Duplicados detectados'])
    w.writerows(rows)
print('CSV',len(rows))
