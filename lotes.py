"""Lotes de enlaces directos visibles. La IA no elige destinos ni descarga por su cuenta."""
import asyncio
import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time
import unicodedata
import winreg
import zipfile

from indicador import Visible,cursor
from local import Aviso, ROOT, DATA

TIPOS = {
    "excel": {"xlsx","xls","xlsb","xlsm","ods","csv"},
    "pdf": {"pdf"}, "texto":{"txt","md","json","csv","xml","log"},
    "imagen":{"jpg","jpeg","png","webp","avif","bmp","gif"},
    "documento":{"docx","doc","odt","rtf","pptx","pdf"},
    "parte":{"zip","rar","7z","gz","bz2","tar","xz","zst"},
    "audio":{"mp3","wav","ogg","flac","m4a"},
    "video":{"mp4","mkv","webm","mov"},
}
ADMITIDOS = set.union(*TIPOS.values())


def simple(s):
    return "".join(c for c in unicodedata.normalize("NFKD",s.casefold()) if not unicodedata.combining(c))


def descargas():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
            ruta = Path(os.path.expandvars(winreg.QueryValueEx(k,"{374DE290-123F-4565-9164-39C4925E467B}")[0]))
    except OSError:
        ruta = Path.home() / "Downloads"
    if not ruta.is_absolute() or str(ruta).startswith("\\\\") or not ruta.is_dir():
        raise Aviso("No encontré una carpeta local de Descargas.")
    return ruta


def leer():
    try:
        p = subprocess.run([str(ROOT/"Lectura.exe")], capture_output=True, encoding="utf-8",
                           stdin=subprocess.DEVNULL, timeout=14, creationflags=subprocess.CREATE_NO_WINDOW)
    except subprocess.TimeoutExpired:
        raise Aviso("La página tardó demasiado en exponer los enlaces visibles.")
    if p.returncode:
        raise Aviso(p.stderr.strip() or "No pude identificar la página.")
    return json.loads(p.stdout)


def parte(name):
    for pat in (r"(?i)^(.*?)(?:[ ._-]?(?:part(?:e)?|vol)[ ._-]?)(\d+)(\.(?:rar|zip|7z))$",
                r"(?i)^(.*\.(?:7z|zip|rar|tar|gz|xz))\.(\d{3,6})()$",
                r"(?i)^(.*)\.([0-9]{3,6})()$"):
        m = re.fullmatch(pat,name)
        if m:
            return (m[1]+m[3]).casefold(), int(m[2])
    return None


def extension(name):
    suf = name.casefold().rsplit(".",1)[-1]
    if suf.isdecimal() and parte(name):
        return "parte"
    return suf if suf in ADMITIDOS else ""


def valido(name):
    return bool(0 < len(name) <= 235 and "." in name and not name.startswith(".")
        and name.strip()==name and not os.path.isreserved(name)
        and not re.search(r'[\x00-\x1f\\/:*?"<>|\u202a-\u202e\u2066-\u2069]',name) and extension(name))


def candidatos(page,text):
    q = simple(text)
    if re.search(r"\b(?:no descarg\w*|excepto|menos|salvo|exclu\w*)\b",q):
        raise Aviso("Para excluir archivos, indica el formato y desmarca los que no quieras en la lista.")
    types = set(re.findall(r"(?:^|\s)\.([a-z0-9]{1,8})\b",q))
    exact = re.findall(r"[\w-]+(?:\.[\w-]+)*\.[a-z0-9]{2,6}\b", q)
    if not types:
        for term,group in TIPOS.items():
            if re.search(r"\b"+term+r"(?:s|es)?\b",q):
                types.update(group)
        if "hoja de calculo" in q:
            types.update(TIPOS["excel"])
        if "parte" in q or "comprimido" in q:
            types.update(TIPOS["parte"]|{"parte"})
    wanted = re.search(r"\b(\d{1,7})\s*(?:archivos?|partes?|enlaces?|hojas?|excel|pdfs?|imagenes|documentos?)\b",q)
    if not wanted:
        wanted = re.search(r"\b(?:descarg\w*|baja\w*)\s+(?:l[oa]s?\s+)?(\d{1,7})\b",q)
    count = int(wanted[1]) if wanted else None
    if count == 0:
        raise Aviso("La cantidad solicitada es cero. No inicié ninguna descarga.")
    if count is None:
        words = "un uno una dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciseis diecisiete dieciocho diecinueve veinte".split()
        m = re.search(r"\b("+"|".join(words)+r")\s+(?:archivos?|partes?|enlaces?|hojas?|excel|pdfs?|imagenes?|documentos?)\b",q)
        if m:
            count = max(1,words.index(m[1])-1)
    quoted = re.findall(r'["“«]([^"”»]+)["”»]',q)
    files, seen, names = [],set(),{}
    for row in page["links"]:
        name = row["file"]
        if not valido(name) or row["id"] in seen:
            continue
        if types and extension(name) not in types:
            continue
        if quoted and not any(term in simple(name) for term in quoted):
            continue
        if exact and not any(simple(name)==f or simple(name).endswith(" "+f) for f in exact):
            continue
        if name.casefold() in names:
            raise Aviso("Hay enlaces con el mismo nombre y destinos distintos: " + name + ". Acota la página.")
        seen.add(row["id"])
        names[name.casefold()] = row
        files.append(row)
    return files, count


def evaluar(files,count):
    if not files:
        return "No encontré enlaces directos compatibles visibles. Muestra la lista de archivos en el navegador."
    if count is not None and len(files) != count:
        diff = count-len(files)
        return ("Faltan " + str(diff) if diff>0 else "Sobran " + str(-diff)) + " respecto a los " + str(count) + " solicitados."
    groups = {}
    for row in files:
        p = parte(row["file"])
        if p:
            groups.setdefault(p[0],[]).append(p[1])
    for group,parts in groups.items():
        if len(set(parts)) != len(parts):
            return "Número de parte duplicado en " + group
        start = 0 if min(parts)==0 else 1
        for i,n in enumerate(sorted(parts),start):
            if i != n:
                return f"No veo la parte {i} de {group}."
    return ""


def resumen(files):
    return "\n".join(row["file"] for row in files)


def stable(path):
    if path.is_symlink() or not path.is_file():
        return None
    stat = path.stat()
    return (stat.st_size,stat.st_mtime_ns) if stat.st_size else None


def verificar(path):
    sig = stable(path)
    if not sig:
        return None
    try:
        with path.open("rb") as f:
            prefix=f.read(512).lstrip().lower()
            if prefix.startswith((b"<!doctype html",b"<html",b"mz\x90\x00")):
                return None
            if path.suffix.lower()==".pdf" and not prefix.startswith(b"%pdf-"):
                return None
            f.seek(0)
            if path.suffix.lower() in (".xlsx",".xlsm",".docx",".pptx",".ods"):
                with zipfile.ZipFile(f) as z:
                    required={".xlsx":"xl/workbook.xml",".xlsm":"xl/workbook.xml",
                              ".docx":"word/document.xml",".pptx":"ppt/presentation.xml",".ods":"content.xml"}
                    if required[path.suffix.lower()] not in z.namelist():
                        return None
                f.seek(0)
            digest = hashlib.file_digest(f, "sha256").hexdigest()
        return digest if stable(path)==sig else None
    except (OSError,zipfile.BadZipFile):
        return None


def parcial(path):
    return any(Path(str(path)+e).exists() for e in (".crdownload",".part",".tmp",".download"))


def esperar(path, stop, timeout=180):
    end = time.monotonic()+timeout
    last = since = None
    while time.monotonic()<end:
        if stop.wait(.25):
            raise Aviso("Lote detenido. Los archivos confirmados se conservaron.")
        try:
            now = stable(path) if not parcial(path) else None
        except OSError:
            now = None
        if now and now==last and time.monotonic()-since >= 1.25:
            if digest:=verificar(path):
                return digest
            raise Aviso("No pude validar el contenido de "+path.name+". No repetí el clic.")
        if now!=last:
            since = time.monotonic()
            last = now
    raise Aviso("Descarga pendiente: "+path.name+". Revisa el navegador y la carpeta de destino.")


class Registro:
    def __init__(self, file):
        self.file = file
        self.items = json.loads(file.read_text("utf-8")) if file.is_file() else {}

    def marcar(self, id, digest):
        self.file.parent.mkdir(parents=True,exist_ok=True)
        self.items[id] = digest
        tmp=self.file.with_suffix(".new")
        tmp.write_text(json.dumps(self.items),"utf-8")
        os.replace(tmp,self.file)


def procesar(page,files,folder,journal,stop,send,click,read=leer,wait=esperar):
    import motor
    total=len(files)
    done=0
    for row in files:
        if not motor.punto(stop):
            raise Aviso("Lote cancelado.")
        path=folder/row["file"]
        key=row["id"]
        if parcial(path):
            raise Aviso("Aún hay una descarga parcial de "+path.name+". No la dupliqué.")
        if path.exists() or path.is_symlink():
            if not journal.items.get(key) or verificar(path)!=journal.items[key]:
                raise Aviso("Ya existe un archivo sin verificar. No lo reemplacé: "+path.name)
        else:
            current=read()
            link=next((x for x in current["links"] if x["id"]==key and x["file"]==path.name),None)
            if current["page"]!=page["page"] or not link:
                raise Aviso("La página o el enlace cambiaron. El lote se detuvo antes del clic.")
            send("progress",f"Descargando {done+1} de {total} · {path.name}",value=done,total=total)
            if stop.is_set():raise Aviso("Lote cancelado.")
            click(current,link)
            digest=wait(path,stop)
            journal.marcar(key,digest)
        done+=1
        send("progress",f"Verificado {done} de {total} · {path.name}",value=done,total=total)
    return f"{done} de {total} archivos comprobados en Descargas. No abrí los archivos."


def pulsar(page,row,stop):
    from freefall.act.backend import make_input_backend
    from freefall.act.executor import Executor
    from freefall.act.interrupt import UserInputMonitor
    from freefall.act.mapping import Mapping
    from freefall.capture.backends import make_backend
    from freefall.capture.capturer import Capturer
    from freefall.capture.displays import pick_display
    from freefall.clock import SessionClock
    from freefall.commands import Command
    from freefall.decide import get_decider
    from freefall.safety import KillSwitch, SafetyGate
    clock = SessionClock()
    kill = KillSwitch()
    monitor = UserInputMonitor(kill, on_user_input=lambda *_: kill.trigger("input")).start()
    stop.callback=lambda:kill.trigger("stop")
    try:
        if monitor.error or stop.is_set():
            raise Aviso("No se puede supervisar esta acción. No hice clic.")
        backend=make_input_backend(True)
        if getattr(backend,"name","")=="sendinput":
            def comprobar():
                if stop.is_set() or ctypes.windll.user32.GetForegroundWindow()!=page["hwnd"]:
                    raise Aviso("Cambió el navegador antes del clic.")
            backend=Visible(backend,kill,comprobar)
        executor = Executor(backend,clock,kill,live=True)
        capture=Capturer(make_backend(),pick_display(),clock,max_edge=4096)
        frame=capture.capture_once()
        point=Mapping.for_frame(frame).to_shot(row["x"],row["y"]) if frame else None
        if not point:
            raise Aviso("Deja la página en la pantalla principal.")
        x,y=point
        cmd=Command("click",{"x":x,"y":y},f"click {x} {y}")
        async def one():
            gate=SafetyGate(get_decider("local"),live=True,confirmations=True)
            v=await gate.check(cmd,frame,"Clic en un enlace de archivo visible seleccionado por el usuario.")
            if v.action!="allow":
                raise Aviso("La protección detuvo el clic. Revisa el enlace en el navegador.")
            fresh=leer()
            if fresh["page"]!=page["page"] or row not in fresh["links"] or kill.stopped or stop.is_set():
                raise Aviso("El destino se movió o cambió la entrada. No hice clic.")
            if ctypes.windll.user32.GetForegroundWindow()!=page["hwnd"]:
                raise Aviso("Cambió la ventana activa. No hice clic.")
            try:
                res=await executor.execute(cmd,frame)
                if not res.injected or res.error or res.unconfirmed:
                    raise Aviso("No pude confirmar el clic. No lo repetí.")
                cursor.emit(res)
            finally:
                executor.release_all()
        asyncio.run(one())
    finally:
        monitor.stop()
        stop.callback=None


def lote(text,live,send,stop,ask):
    send("status","Leyendo enlaces visibles…")
    page=leer()
    files,count=candidatos(page,text)
    if files:
        send("plan",f"{len(files)} enlaces distintos\n"+resumen(files))
    if not files or (count and len(files)<count):
        raise Aviso(evaluar(files,count))
    if not live:
        issue=evaluar(files,count)
        return "Simulación sin descargas. "+(issue or f"Encontré {len(files)} enlaces compatibles.")
    selected=ask("Selecciona los archivos que quieres descargar mediante el navegador.",
                 files=[r["file"] for r in files],count=count or 0)
    if not isinstance(selected,list):
        raise Aviso("Lote cancelado.")
    files=[r for i,r in enumerate(files) if i in selected]
    if issue:=evaluar(files,count):
        raise Aviso(issue)
    if stop.wait(1):
        raise Aviso("Tarea cancelada.")
    return procesar(page,files,descargas(),Registro(DATA/"descargas.json"),stop,send,
                    lambda p,r:pulsar(p,r,stop))
