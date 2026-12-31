import sys, json, time
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parents[1]/'voz'))
import reconocer as r
r.send=lambda *a,**kw:None
samples=json.load(sys.stdin)
model=r.cargar()
with (D/'voz.jsonl').open('w',encoding='utf8') as f:
 for k in range(3):
    for i,audio in enumerate(samples):
        t=time.monotonic()
        txt=r.reconocer(model,r.escuchar(False,audio))
        data=dict(k=k,i=i,text=txt,ms=round((time.monotonic()-t)*1000),gpu=model.model.device)
        print(json.dumps(data),file=f,flush=True)
        print(json.dumps(data),flush=True)
