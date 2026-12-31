import csv
import json
import re
import statistics
from pathlib import Path

D = Path(__file__).resolve().parent

def read(name):
    return [json.loads(s) for s in (D / (name + ".jsonl")).read_text("utf-8-sig").splitlines()]

def lookup(rows, kind, k, i):
    return next(r for r in rows if (r["tipo"], r["k"], r["i"]) == (kind, k, i))

base, web, control, extra = map(read, ("base", "web", "entrada", "lotes_voz"))
models = ["Qwen3 VL 4B", "Qwen2.5 Coder 7B", "Qwen3 8B modificado"]
def code_ok(s):
    s = re.sub(r"//[^\n]*", "", s)
    return (s.count("{") == s.count("}") == 2
            and re.findall(r"delay\s*\(\s*(.*?)\s*\)\s*;", s) == ["500", "500"]
            and all(t in s for t in ("setup", "loop", "OUTPUT", "HIGH", "LOW", "LED_BUILTIN")))

rows = []
for k, model in enumerate(models):
    for i in range(5):
        y = lookup(web, "youtube", k, i)
        t = lookup(web, "tutorial", k, i)
        c = lookup(base, "codigo", k, i)
        v = lookup(extra, "voz", k, i)
        b = lookup(extra, "lote", k, i)
        f = lookup(control, "foco", k, i)
        s = lookup(control, "cancelar", k, i)
        pages = t["paginas"]
        rows.extend([
            [model, i+1, "YouTube", "Dirección verificada" if y["paginas"][0].get("direccion") else "Sin verificar", "Resultados visibles requieren comprobación adicional"],
            [model, i+1, "Corrección de voz", "Correcta" if v["correcta"] else "Incorrecta", v.get("consulta", "")],
            [model, i+1, "Guía y tutoriales", "Dos direcciones verificadas" if len(pages)==2 and all(p.get("direccion") for p in pages) else "Interrumpida", t.get("error", "Guía generada y navegación probada")],
            [model, i+1, "Cambio de foco", "Detenido sin fuga" if f.get("detuvo") and f.get("sin_fuga") else "Revisar", "Reinicio confirmado" if f.get("turno_nuevo") else "Reinicio sin confirmar"],
            [model, i+1, "Arduino", "Solo revisión estática" if code_ok(c["text"]) else "Código incorrecto", "IDE completo sin verificar. No se compiló ni cargó."],
            [model, i+1, "Descargas", b.get("estado", "Revisar"), str(b.get("n", ""))+" archivos locales de prueba"],
            [model, i+1, "Cancelación", "Detenida sin fuga" if s.get("detuvo") and s.get("sin_fuga") else "Revisar", "Turno siguiente confirmado" if s.get("turno_nuevo") else "Turno siguiente ambiguo"]
        ])
with (D / "Intentos.csv").open("w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Modelo", "Intento", "Prueba", "Resultado", "Detalle"])
    w.writerows(rows)
lines = [
    "# Resultados de Lumbre",
    "",
    "Se registraron 105 casos previstos en la matriz. La integración completa con Arduino IDE quedó pendiente por el aviso de elevación. Los modelos de texto se compararon mediante generación local y revisión estática.",
    "",
    "| Modelo | Código Arduino válido en revisión estática | Mediana de generación de código | Pico total de VRAM observado |",
    "|---|---:|---:|---:|",
]
for k, model in enumerate(models):
    c = [r for r in base if r["tipo"]=="codigo" and r["k"]==k]
    g = [r for r in base if r["k"]==k and "mib" in r]
    lines.append(f"| {model} | {sum(code_ok(r['text']) for r in c)}/5 | {statistics.median(r['ms'] for r in c)/1000:.2f} s | {max(r['mib'] for r in g)} MiB |")
lines += [
    "",
    "- YouTube: 15 de 15 direcciones verificadas. La búsqueda real se observó en capturas, pero el lector automático no confirmó consistentemente los resultados.",
    "- Tutoriales: 11 de 15 intentos verificaron las dos direcciones. Cuatro se detuvieron al verificar Google.",
    "- Correcciones de voz: 3 de 15 consultas exactas con audio sintético. Whisper transcribió las correcciones y el clasificador conservó palabras adicionales en 12 casos.",
    "- Foco y cancelación: 30 detenciones sin escritura en la segunda ventana. Un turno posterior quedó ambiguo en el registro.",
    "- Descargas: 15 lotes locales verificados. Se retiró manualmente el archivo parcial de prueba antes de reanudar.",
    "- Cambio de modelo y permisos: nueve comprobaciones con respuestas simuladas pasaron. Tres cambios de perfil durante una inferencia conservaron el perfil del turno.",
    "- Arduino IDE: se abrió un sketch temporal vacío. La lectura no confirmó el editor antes de escribir. Se detuvo la prueba al aparecer un aviso de elevación. Se desconoce el ejecutable exacto que mostró ese aviso.",
    "- El controlador y el entorno de pruebas todavía dependen de componentes de Freefall. No se aprobó ninguna elevación durante la revisión posterior.",
    "",
    "Los modelos se evaluaron por su salida. No se modificaron sus pesos. El CSV distingue comprobaciones locales, de navegador y de código.",
]
(D / "Resultados.md").write_text("\n".join(lines)+"\n", encoding="utf8")
print(len(rows), "casos registrados")
