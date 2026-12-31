"""Contratos de conversación y tareas. Sin ratón, teclado ni acceso a la red."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import unittest, threading
from unittest.mock import patch,Mock
import dialogo as d, lumbre, manos, perfiles, secuencias as s
from acciones import Tarea as T, direccion
from local import Aviso

def turnos(*frases,modo="reply",nivel="full"):
    pendiente=""
    for frase in frases:
        plan,dato,detalle=d.resolver(frase,dict(mode=modo,pending=pendiente),nivel)
        pendiente=d.contexto(dato,nivel,modo) if dato else ""
        yield plan,detalle

def web(destino,tema):
    return T("sitio",destino,tema)

def casos(tema,imagen):
    g=web("google",tema)
    y=web("youtube",tema)
    i=web("imagenes",imagen)
    suma=T("cuenta","calculadora","aleatoria")
    a=T("app","calculadora")
    guia=T("guia",tema)
    tut=[web(x,"tutorial "+tema) for x in ("google","youtube")]
    yield ("Busca videos de "+tema+" en YouTube",), [y]
    yield ("Te lo perdono, abre YouTube en Google y busca videos de "+tema,), [y]
    yield ("Busca "+tema+" en Google y luego busca fotos de "+imagen+" en Google",), [g,i]
    yield (f"Busca en Google {tema}, después busca videos del mismo tema en YouTube, luego busca fotos de {imagen} y al final haz una suma aleatoria en la calculadora",), [g,y,i,suma]
    yield (f"Haz una guía sobre {tema}, busca tutoriales en Google y YouTube, después busca imágenes de {imagen} y al final abre la calculadora",),[guia,*tut,i,a]
    yield (f"Busca {tema} en Google y YouTube y luego imágenes de {imagen} en Google",),[g,y,i]
    yield (f"Busca en Google {tema} y en YouTube también",),[g,y]
    yield (f"Busca {tema} en Google, luego eso en YouTube y al final imágenes de {imagen}",),[g,y,i]
    yield (f"Busca {tema} en Google, abre YouTube y busca lo mismo",),[g,y]
    yield (f"Busca {tema} en Google y busca fotos de eso en Google",),[g,web("imagenes",tema)]
    yield (f"Hazme una guía de {tema} y abre un tutorial en Google y otro en YouTube",),[guia,*tut]
    yield (f"Busca primero en Google y después en YouTube {tema}",),[g,y]
    yield (f"Videos de {tema} en YouTube","sí"),[y]
    yield ("Busca en YouTube",tema),[y]
    yield ("Busca "+tema,"Google"),[g]
    yield ("YouTube","Busca videos de "+tema),[y]
    yield ("Mabre, YouTube","Puscar "+tema),[y]
    yield ("Abre el programa","Calculadora"),[a]
    yield (f"Busca {tema} en YouTube, perdón, {imagen}",),[web("youtube",imagen)]
    yield (f"Busca {tema} en Google y luego lo mismo en YouTube y después haz una cuenta aleatoria en la calculadora",), [g,y,suma]

TEMAS=[("origami","grullas"),("carpinteria","sillas"),("python","robots"),("camarones fritos","platillos"),("astronomia","planetas")]

class Dialogo(unittest.TestCase):
    def test_falta_objetivo(self):
        for lenguaje in ("Java","Python","Arduino"):
            for mode in ("chat","reply"):
                r=list(turnos("Haz un programa en "+lenguaje,"Que sume dos números",modo=mode))
                self.assertEqual(r[0][0][0].ruta,"aclarar")
                self.assertEqual(r[1][0],[T("codigo",lenguaje)])
        self.assertEqual(list(turnos("Hazme una guía","Origami"))[-1][0],[T("guia","origami")])
        for t in ("Escribe código Java","Abre Arduino y haz algo","Haz cualquier cosa en la calculadora",
                  "Busca en internet","Dame algo de código","Escribe un script en Python que haga algo"):
            with self.subTest(t=t):
                for plan,_ in turnos(t,"lo que sea","pues hazlo"):
                    self.assertEqual(plan[0].ruta,"aclarar")

    def test_ejemplos_python(self):
        base="Fundamentos de Python. Practica con variables y revisa el resultado esperado. "
        self.assertTrue(s.guia_util(base+"\x60mi_variable = 3\x60","python"))
        self.assertFalse(s.guia_util(base+"\x60mi variable = 3\x60","python"))
        self.assertFalse(s.guia_util(base+"\x60\x60\x60python\nprint(1\n\x60\x60\x60","python"))
        with patch.object(s,"modelo"),patch.object(s,"preguntar",return_value="x y = 1"),patch("manos.Manos") as manos_fake:
            with self.assertRaises(Aviso):s.ejecutar([T("codigo","Python"),T("borrador","bloc de notas")],"",Mock(),threading.Event(),Mock())
            manos_fake.assert_not_called()

    def test_mas_natural(self):
        casos=[
            ("Quisiera que me buscaras patos en YouTube",[web("youtube","patos")]),
            ("Enséñame fotos de grullas",[web("imagenes","grullas")]),
            ("En YouTube busca recetas con pollo. Después busca imágenes de tacos",[web("youtube","recetas con pollo"),web("imagenes","tacos")]),
            ("Abre Google y busca fotos de castillos. En otra pestaña busca tutoriales de dibujo en YouTube",[web("imagenes","castillos"),web("youtube","tutorial dibujo")]),
            ("Abre YouTube y busca videos de perros, luego haz lo mismo pero con gatos",[web("youtube","perros"),web("youtube","gatos")]),
            ("Quiero una guía de Python y videos sobre eso en YouTube",[T("guia","python"),web("youtube","python")]),
            ("Quiero aprender a usar Git. Hazme una guía y busca tutoriales en Google y YouTube",[T("guia","usar git"),web("google","tutorial usar git"),web("youtube","tutorial usar git")])]
        for texto,esperado in casos:
            with self.subTest(texto=texto):self.assertEqual(next(turnos(texto))[0],esperado)
        for texto in ("Dame una guía de soldadura, después haz otra cosa","Abre mi archivo","Haz una guía de algo",
                      "Busca eso que te dije antes en Google","Busca en Google una foto de lo que sea","Hazlo como tú quieras",
                      "El video","Busca Python en Google y en YouTube, luego haz lo que creas conveniente"):
            with self.subTest(texto=texto):self.assertEqual(next(turnos(texto))[0][0].ruta,"aclarar")

    def test_ultimo_tema_verificado(self):
        with patch("manos.Manos") as mock,patch.object(lumbre,"send") as send, \
             patch.object(lumbre,"permiso",return_value=True),patch.object(lumbre.stop,"wait",return_value=False):
            ctl=mock.return_value.sesion.return_value.__enter__.return_value
            lumbre.run(dict(mode="reply",permission="full",text="Busca en Google camarones fritos",pending=""))
            memo=send.call_args.kwargs["pending"]
            for t in ("Lo mismo en YouTube","Haz lo mismo en YouTube","Busca la receta en YouTube"):
                plan,_,detalle=d.resolver(t,dict(mode="reply",pending=memo),"full")
                self.assertEqual(plan,[web("youtube","camarones fritos")])
                self.assertIn("camarones fritos",detalle)
            ctl.navegar.side_effect=Aviso("Foco perdido")
            lumbre.run(dict(mode="reply",permission="full",text="Busca en Google camarones fritos",pending=""))
            self.assertNotIn("pending",send.call_args.kwargs)

    def test_click_lectura_transitoria(self):
        m=object.__new__(manos.Manos)
        m.stop=Mock()
        m.revisar=Mock()
        c=dict(hwnd=1,proc="chrome",x=30,y=50,hit=True)
        for fin,exito in [(c,True),(dict(c,x=45),False),(dict(c,hwnd=2),False)]:
            clicks=[]
            m.mirar=Mock(side_effect=[None,None,fin])
            def actuar(*args):
                if args[-1]():clicks.append(args[1])
            m.accion=actuar
            with patch.object(manos,"visible"):
                m.clic("pestana","",c,"Prueba")
            self.assertEqual(clicks,["click"] if exito else [])

    def test_cambio_ventana_durante_guia(self):
        m=object.__new__(manos.Manos)
        m.frente_inicial=Mock(return_value=8)
        m.revisar=Mock()
        with self.assertRaises(Aviso):m.mismo_frente(20)

    def test_guia_descarta_enlaces(self):
        texto="Python permite representar datos sencillos. Practica sumando enteros y comprueba el resultado."
        for mala in ("Descarga Python en falso.invalid.exe", "Python puede instalarse desde falso.org/test",
                     "Aprende Python y visita https://example.invalid", "Python 字 mezcla incorrecta"):
            with patch.object(s,"modelo"),patch.object(s,"preguntar",side_effect=[mala,texto]) as redacta:
                self.assertEqual(s.redactar(T("guia","python"),"",Mock()),texto)
                self.assertEqual(redacta.call_count,2)
        with patch.object(s,"modelo"),patch.object(s,"preguntar",return_value="http://example.invalid") as redacta,patch("manos.Manos") as mock:
            with self.assertRaises(Aviso):s.ejecutar([T("guia","python"),web("google","python")],"",Mock(),threading.Event(),Mock())
            mock.assert_not_called()
            self.assertEqual(redacta.call_count,2)

    def test_lotes_con_interrupcion(self):
        for tema,foto in TEMAS:
            texto=f"Haz una guía sobre {tema}, busca tutoriales en Google y YouTube, después busca imágenes de {foto}, luego busca en Google ejercicios de {tema} y al final haz una cuenta aleatoria en la calculadora"
            plan=s.ordenar(texto)
            self.assertEqual([p.ruta for p in plan],["guia","sitio","sitio","sitio","sitio","cuenta"])
            enlaces=[direccion(p) for p in plan if p.ruta=="sitio"]
            for cortar in range(5):
                with self.subTest(tema=tema,cortar=cortar),patch("manos.Manos") as mock,patch.object(s,"redactar",return_value="Resumen local"):
                    ctl=mock.return_value.sesion.return_value.__enter__.return_value
                    ctl.navegar.side_effect=[None]*cortar+[Aviso("Foco perdido")]
                    ctl.cuenta_aleatoria.return_value="Suma verificada"
                    resultado=s.ejecutar(plan,texto,Mock(),threading.Event(),Mock())
                    self.assertEqual([c.args[0] for c in ctl.navegar.call_args_list],enlaces[:cortar+1])
                    if cortar<4:
                        self.assertIn(f"paso {cortar+2} de 6",resultado)
                        ctl.cuenta_aleatoria.assert_not_called()
                    else:ctl.cuenta_aleatoria.assert_called_once()

    def test_matriz(self):
        for modo in ("chat","reply"):
            for conjunto in TEMAS:
                for frases,esperado in casos(*conjunto):
                    if modo!="reply" and frases[0].startswith("Mabre"):continue
                    with self.subTest(modo=modo,frases=frases):
                        resultados=list(turnos(*frases,modo=modo))
                        if len(frases)>1:
                            self.assertEqual(resultados[0][0][0].ruta,"aclarar")
                            self.assertIn(s.etiqueta(esperado[0]),resultados[-1][1])
                        self.assertEqual(resultados[-1][0],esperado)

    def test_no_repite_preguntas(self):
        for frase in ("Busca algo","YouTube","Haz eso","Abre el programa","Guarda el archivo",
                      "Busca en YouTube la receta","Busca videos de cocina","Busca en Google el mismo tema"):
            with self.subTest(frase=frase):
                respuestas=list(turnos(frase,"no sé","lo de antes","pues hazlo","tú sabes","sí"))
                self.assertTrue(all(plan[0].ruta=="aclarar" for plan,_ in respuestas))
                self.assertLessEqual(sum("?" in plan[0].destino for plan,_ in respuestas),1)
                self.assertEqual(list(turnos(frase,"no sé","Abre Calculadora"))[-1][0],[T("app","calculadora")])

    def test_privacidad_y_no_inventar(self):
        for t in ("Busca mi contraseña en Google","Busca en YouTube mi correo","Busca lo de antes en YouTube",
            "No abras Google y no busques nada","Busca en Google flores pero sin hacerlo","Solo simula abrir YouTube",
            "Busca Python en Google, luego envía el enlace a alguien","Busca en YouTube el video y abre Google",
            "Haz una guía de python, luego busca tutoriales en YouTube y finalmente borra las fotos",
            "Busca algo en Google y después haz una cuenta aleatoria en la calculadora",
            "Abre la otra aplicación","Te lo perdono, no abras YouTube", "Si te digo abre Chrome qué harías"):
            with self.subTest(text=t):
                plan,_=next(turnos(t))
                self.assertIn(plan[0].ruta,("aclarar","chat","info"))

    def test_sin_reusar_tarea(self):
        for r in ("pues hazlo","adelante","lo mismo","sí","hazlo"):
            req=dict(mode="reply",pending="",history=[dict(role="user",content="Abre Google y abre YouTube"),
                dict(role="assistant",content="Entendido, voy a hacerlo.")])
            self.assertNotIn(d.resolver(r,req,"full")[0][0].ruta,s.VISIBLES)
        for reply in ("No","Olvídalo","Mejor no","Cancela"):
            plan=list(turnos("Busca en YouTube",reply))[-1][0]
            self.assertIn("Cancelé",plan[0].destino)

    def test_aislar_aclaracion(self):
        memo=d.contexto(("destino","patos"),"full","reply")
        for modo,nivel in [("chat","full"),("reply","ask")]:
            self.assertEqual(d.resolver("YouTube",dict(mode=modo,pending=memo),nivel)[0][0].ruta,"aclarar")
        with patch.object(perfiles,"actual",perfiles.Config(modelo="otro")):
            self.assertFalse(d.recuperar(dict(mode="reply",pending=memo),"full"))
        with patch.object(d.time,"monotonic",return_value=1e12):
            self.assertFalse(d.recuperar(dict(mode="reply",pending=memo),"full"))

    def test_confirmar_combinada(self):
        def rechazar(kind,text,**fields):
            if kind=="action":
                self.assertTrue(fields["confirm"])
                self.assertIn("camaron",fields["detalle"])
                lumbre.answers.put(dict(token=fields["token"],ok=False))
        with patch.object(lumbre,"send",side_effect=rechazar) as send,patch.object(lumbre,"ejecutar") as ejecutar:
            lumbre.run(dict(mode="reply",permission="full",text="Busca cómo se hacen camarones fritos con queso crema",pending=""))
            memo=send.call_args.kwargs["pending"]
            lumbre.run(dict(mode="reply",permission="full",text="YouTube",pending=memo))
            ejecutar.assert_not_called()
            self.assertIn("cancelada",send.call_args.args[1])

    def test_identidad(self):
        key=perfiles.actual.modelo
        inventario=[dict(modelKey=key,identifier=perfiles.alias(key),displayName="Modelo A",quantization=dict(name="Q4_K_M"))]
        with patch.object(perfiles,"inventario",return_value=inventario),patch.object(lumbre,"modelo") as cargar, patch.object(lumbre,"send") as send:
            for frase in ("Qué modelo usas", "Sé que eres Lumbre, pero qué modelo de ya eres", "Qué modelo de ella eres",
                         "Qué modelo local estás usando","¿Cuál es tu modelo?"):
                lumbre.run(dict(mode="reply",text=frase,permission="full",pending=""))
                self.assertIn("Modelo A (Q4_K_M)",send.call_args.args[1])
            cargar.assert_not_called()
        with patch.object(perfiles,"inventario",side_effect=OSError):
            self.assertIn("No pude comprobar",d.identidad())
        self.assertFalse(d.contestar("¿Qué modelo me recomiendas para Java?"))

    def test_no_fingir(self):
        for text in ("Ya abrí YouTube en Google y busco videos de patos.","Entendido. Busco videos de miedo en YouTube.",
                     "Buscando videos de miedo. Ahora abriendo Google.","He descargado el archivo.","Voy a abrir el navegador."):
            for modo in ("chat","reply"):
                with self.subTest(text=text,modo=modo),patch.object(lumbre,"modelo"),patch.object(lumbre,"chat",return_value=text), \
                     patch.object(lumbre,"conversar",return_value=text),patch.object(lumbre,"send") as send,patch.object(lumbre,"permiso") as permiso:
                    lumbre.run(dict(mode=modo,text="¿Cómo funciona YouTube?",permission="full"))
                    permiso.assert_not_called()
                    self.assertIn(d.INFORME,send.call_args.args[1])
        for text in ("Para abrir Google, haz clic en el icono.","Puedes buscar vídeos en YouTube.","¿Quieres que te dé los pasos?"):
            self.assertFalse(d.afirmacion(text))

    def test_direccion(self):
        url=direccion(web("imagenes","mesa roja"))
        for cambio in ("&ei=123","&source=www&ved=abc","&sca_esv=123&sei=456"):
            self.assertFalse(manos.coincide(url,url+cambio))
            self.assertTrue(manos.destino_final(url,url+cambio))
        for valor in (url+"&q=otra",url.replace("udm=2","udm=7"),url.replace("www.google.com","google.com.ejemplo.org"),
                      url.replace("https","http"),url+"#externo",url+"&otra=1",url+"&url=https://example.org"):
            self.assertFalse(manos.destino_final(url,valor))

    def test_fallo_en_paso_dos(self):
        with patch("manos.Manos") as mock:
            m=mock.return_value.sesion.return_value.__enter__.return_value
            m.navegar.side_effect=["video",Aviso("Cambió el foco")]
            texto="Busca videos de patos en YouTube, luego busca fotos de gatos y por último haz una suma aleatoria en la calculadora"
            mensaje=s.ejecutar(s.ordenar(texto),texto,Mock(),threading.Event(),Mock())
            self.assertIn("paso 2 de 3",mensaje)
            self.assertEqual(m.navegar.call_count,2)
            m.cuenta_aleatoria.assert_not_called()

    def test_foco_entre_pasos(self):
        m=object.__new__(manos.Manos)
        m.navegador=3
        m.ver=Mock(return_value=dict(hwnd=4,proc="chrome"))
        m.accion=Mock()
        with self.assertRaises(Aviso):m.navegar("https://www.google.com/")
        m.accion.assert_not_called()

if __name__=="__main__":unittest.main()
