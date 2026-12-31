"""Lumbre Voz. Motor de reconocimiento privado, sin servidor ni selección de modelos."""
import os, sys, time, re, math, base64, json, threading, queue, hashlib
from pathlib import Path
from collections import deque
ROOT=Path(os.environ["LOCALAPPDATA"])/"Lumbre"/"Voz-v1"
MODEL=ROOT/"modelo"
BIN=MODEL/"model.bin"
SHA="3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671"
os.environ.update(HF_HUB_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1",TRANSFORMERS_OFFLINE="1",
                  OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1")
dlls=[]
def cuda():
    for package in ("cublas","cuda_nvrtc","cudnn"):
        path=ROOT/"motor"/"Lib"/"site-packages"/"nvidia"/package/"bin"
        dlls.append(os.add_dll_directory(str(path)))
        os.environ["PATH"]=str(path)+os.pathsep+os.environ.get("PATH","")

class Aviso(Exception):
    pass

stop=threading.Event()
entradas=queue.Queue()
RATE=16000
FRAME=320
SILENCE=75  # 75 bloques de 20 ms
def send(kind,text="",**kw):
    print(json.dumps(dict(kind=kind,text=text,**kw),ensure_ascii=True),flush=True)

def lector():
    import ctypes, msvcrt
    # No bloquear el descriptor de entrada durante la carga de las bibliotecas CUDA.
    handle=ctypes.c_void_p(msvcrt.get_osfhandle(sys.stdin.fileno()))
    available=ctypes.c_ulong()
    peek=ctypes.windll.kernel32.PeekNamedPipe
    try:
        pending=b""
        while not stop.is_set():
            while b"\n" not in pending:
                if not peek(handle,None,0,None,ctypes.byref(available),None):
                    return
                if not available.value:
                    if stop.wait(.015):
                        return
                    continue
                block=os.read(sys.stdin.fileno(),min(65536,available.value))
                if not block:
                    return
                pending+=block
            line,_,pending=pending.partition(b"\n")
            if not line or line.strip()==b"stop":
                return
            req=json.loads(base64.b64decode(line.strip(),validate=True))
            entradas.put(req)
    finally:
        stop.set()
        entradas.put(None)

def cargar():
    acelerado=(ROOT/"usar-cuda").is_file()
    if acelerado:cuda()
    if BIN.stat().st_size!=483546902 or not (MODEL/"tokenizer.json").is_file():
        raise Aviso("Faltan archivos del reconocimiento integrado.")
    from faster_whisper import WhisperModel
    return WhisperModel(str(MODEL),device="cuda" if acelerado else "cpu",device_index=0,compute_type="int8_float16" if acelerado else "int8",
                        cpu_threads=2,num_workers=1,local_files_only=True)

class Pausa:
    def __init__(self):
        import numpy as np
        from faster_whisper.vad import get_vad_model
        self.session=get_vad_model().session
        self.h=np.zeros((1,1,128),dtype=np.float32)
        self.c=np.zeros((1,1,128),dtype=np.float32)
        self.context=np.zeros((1,64),dtype=np.float32)
        self.pending=np.empty(0,dtype=np.float32)
        self.pre=deque(maxlen=22)
        self.audio=[]
        self.high=self.quiet=0
        self.active=False
    def push(self,data,vol):
        import numpy as np
        samples=np.frombuffer(data,dtype="<i2").astype(np.float32)/32768.
        self.pending=np.concatenate((self.pending,samples))
        probability=None
        while len(self.pending)>=512:
            frame=self.pending[:512].reshape(1,512)
            self.pending=self.pending[512:]
            inp=np.concatenate((self.context,frame),axis=1)
            self.context=frame[:,-64:].copy()
            output,self.h,self.c=self.session.run(None,{"input":inp,"h":self.h,"c":self.c})
            probability=float(output.reshape(-1)[0])
            if not self.active:
                self.high=self.high+1 if probability>=.55 else 0
                if self.high>=2:
                    self.active=True
                    self.audio.extend(self.pre)
            else:
                self.quiet=self.quiet+512 if probability<.35 else 0
        if not self.active:
            self.pre.append(data)
            return
        self.audio.append(data)
        if self.quiet>=SILENCE*FRAME:
            return b"".join(self.audio)
        if len(self.audio)>=60*50:
            raise Aviso("La frase superó un minuto. Haz una pausa entre ideas.")

def bloques(sample):
    if sample is not None:
        raw=bytes(6400)+base64.b64decode(sample)+bytes(54400)
        for start in range(0,len(raw),640):
            yield raw[start:start+640].ljust(640,b"\0")
        while not stop.wait(.02):
            yield bytes(640)
        return
    import sounddevice as sd
    try:
        with sd.RawInputStream(samplerate=RATE,channels=1,dtype="int16",blocksize=FRAME) as mic:
            while not stop.is_set():
                data,lost=mic.read(FRAME)
                if lost:
                    raise Aviso("Se interrumpió la entrada del micrófono. Repite la frase.")
                yield bytes(data)
    except sd.PortAudioError as err:
        raise Aviso("No se pudo abrir el micrófono predeterminado de Windows.") from err

def escuchar(continua,sample):
    import numpy as np
    detector=Pausa()
    inicio=time.monotonic()
    last=inicio-1
    stream=bloques(sample)
    try:
        for data in stream:
            if stop.is_set():
                return
            pcm=np.frombuffer(data,dtype="<i2").astype(np.float32)
            db=10*math.log10(max(1e-12,float(pcm@pcm)/(FRAME*32768**2)))
            audio=detector.push(data,db)
            now=time.monotonic()
            if now-last>=.14:
                send("level","Te oigo · pausa 1.5 s para terminar" if detector.active else "Escuchando…",
                     value=max(0,min(100,int((db+65)*1.65))))
                last=now
            if audio:
                return audio
            if not continua and not detector.active and now-inicio>14:
                raise Aviso("No detecté voz. Revisa el micrófono predeterminado de Windows.")
    finally:
        stream.close()

VOCABULARIO=("Lumbre, YouTube, Google Chrome, Google Imágenes, WhatsApp, Windows, Discord, Excel, "
             "LM Studio, ChatGPT, Spotify, Minecraft, The Long Drive, Red Dead Redemption 2, Arthur Morgan, Bluetooth, Python.")
def reconocer(model,pcm):
    import numpy as np
    a=np.frombuffer(pcm,dtype="<i2").astype(np.float32)/32768.
    if len(a)<RATE//5 or np.max(np.abs(a))<.004:
        return ""
    a=np.clip(a*min(6.,.85/max(.001,float(np.max(np.abs(a))))),-1,1)
    segments,_=model.transcribe(a,language="es",task="transcribe",beam_size=5,
        temperature=0.,condition_on_previous_text=False,without_timestamps=True,
        hotwords=VOCABULARIO,vad_filter=True,
        vad_parameters=dict(min_speech_duration_ms=100,min_silence_duration_ms=530,speech_pad_ms=280),
        no_speech_threshold=.6,compression_ratio_threshold=2.35)
    words=[]
    for s in segments:
        if (s.no_speech_prob>.7 and s.avg_logprob<-.65) or s.avg_logprob<-1.35:
            continue
        if s.text.strip():
            words.append(s.text.strip())
    return normalizar(" ".join(words))

def normalizar(text):
    # Conservar la conversación normal. Las formas ambiguas solo se corrigen junto a un verbo de navegación.
    text=re.sub(r"(?i)\b(?:you[ -]?tube|yut[uú]b[e]?|yu[ -]tub[e]?)\b","YouTube",text)
    text=re.sub(r"(?i)(\b(?:abrir|abre|abres|ábreme|busca en|entra a|entra en|ir a|pon)\s+)"
                r"(?:yo en tuve|yo t[uú] me|yo tuf|yo tub|yu tuf|yutuf|yo tuvo|you tuve)(?=\s*[,!.?]|$)",
                r"\1YouTube",text)
    return text.strip()

def main():
    if "--check" in sys.argv:
        with BIN.open("rb") as f:
            if hashlib.file_digest(f,"sha256").hexdigest()!=SHA:
                raise Aviso("El reconocimiento no coincide con el modelo instalado.")
        model=cargar()
        send("check","Motor local verificado.",device=model.model.device,precision=model.model.compute_type)
        return
    # No dejar un lector pendiente de stdin al terminar un dictado de una sola frase.
    threading.Thread(target=lector,daemon=True).start()
    model=None
    while not stop.is_set():
        req=entradas.get()
        if req is None or stop.is_set():break
        try:
            mode=req["mode"]
            if mode not in ("voice","listen"):
                raise Aviso("Este componente solo recibe voz.")
            if model is None:
                send("status","Preparando el reconocimiento de voz local…")
                model=cargar()
            if stop.is_set():break
            sample=req["sample"] if "--voz-sintetica" in sys.argv else None
            pcm=escuchar(mode=="listen",sample)
            if stop.is_set() or pcm is None:break
            send("status","Transcribiendo en español…")
            text=reconocer(model,pcm)
            if stop.is_set():break
            if text: send("dictation",text)
            else: send("retry" if mode=="listen" else "error","No distinguí la frase. Inténtalo otra vez.")
        except Aviso as err:
            send("error",str(err))
        except Exception as err:
            if "--voz-sintetica" in sys.argv:
                import traceback
                traceback.print_exc()
            send("error","No se pudo usar la voz integrada. Revisa la instalación con Preparar voz.bat. "+type(err).__name__)
        if req["mode"]=="voice":return

if __name__=="__main__":
    main()
