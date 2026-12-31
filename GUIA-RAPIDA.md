# Primeros pasos con Lumbre

Lumbre funciona en Windows de 64 bits. Para conversar y planificar tareas necesitas **LM Studio** y un modelo de chat en tu equipo. Puedes empezar sin instalar la voz.

## Conecta tu modelo

1. **Instala Lumbre.** Abre `Instalar Lumbre.exe`, revisa el diagnóstico y pulsa **Instalar Lumbre**. Si descargaste el código de GitHub, extrae primero el ZIP completo y ejecuta `Crear instalador.bat` para generar el instalador.
2. **Prepara tu IA.** Abre [LM Studio](https://lmstudio.ai/download). En **Discover** (Ctrl + 2), busca un modelo para conversación o instrucciones y descárgalo. Si ya tienes uno en **My Models**, puedes usarlo directamente. Si lo tienes como archivo GGUF fuera de LM Studio, sigue la [guía de importación](https://lmstudio.ai/docs/app/advanced/import-model).
3. **Elige el modelo en Lumbre.** Espera a que termine cualquier llamada o tarea. Abre **Configuración → Modelo de LM Studio**, selecciona el que descargaste y pulsa **Guardar cambios**. Lumbre intentará cargarlo en la siguiente petición.
4. **Comprueba la conexión.** En **Chat**, escribe «Explica en dos frases cómo se forma la lluvia» y pulsa Enter. Comprueba que la respuesta muestre el modelo que elegiste. La primera carga puede tardar.

**Si falta el modelo**, comprueba que terminó de descargarse en LM Studio. En Lumbre, cierra Configuración y pulsa la flecha circular junto a **En este equipo**. Vuelve a abrir Configuración. Si el catálogo sigue vacío, comprueba que exista `%USERPROFILE%\.lmstudio\bin\lms.exe`. Lumbre intenta iniciar el servidor de LM Studio en el puerto local `1234`.

**Si falta memoria**, prueba un modelo más pequeño o reduce **Configuración → Tokens y contexto → Contexto total**. Pulsa **Aplicar** y luego **Guardar cambios**. El contexto incluye instrucciones, historial y respuesta. **Respuesta máxima** limita la longitud de salida. Estos límites son comunes a todos los modelos. Las instrucciones de cada perfil se guardan por modelo.

## Prueba las funciones

- **Proyectos.** Pide «Crea un proyecto en Python para guardar turnos del taller en JSON, buscar por cliente y añadir pruebas». Revisa la propuesta antes de pulsar **Crear archivos**. Con **Abrir carpeta** puedes ver el resultado.
- **Pantalla y Descargas.** Empieza con **Simular** y **Solicitar aprobación**. Oculta los datos privados antes de mostrar la pantalla. Las tareas que interpretan capturas necesitan `qwen/qwen3-vl-4b` en LM Studio, aunque elijas otro modelo para conversar.
- **Voz opcional.** Cierra Lumbre y ejecuta `Preparar voz.bat` en `%LOCALAPPDATA%\Programs\Lumbre`. Requiere Python 3.11 de 64 bits con `py` y `pip`. Al volver a abrir Lumbre, usa **F8** para dictar o **Llamada** para conversar. Whisper Small reconoce la voz y el modelo elegido responde.

## Dónde se guardan tus datos

Pulsa **Windows + R**, pega `%USERPROFILE%\.lumbre` y pulsa **Enter**. Cada usuario de Windows tiene su propia carpeta. Los archivos aparecen al usar cada función.

| Dentro de `.lumbre` | Qué encontrarás |
| --- | --- |
| `perfiles.json` y su copia `perfiles.json.bak` | Modelo elegido, nombre visible, instrucciones personalizadas y límites de tokens. |
| `memoria.sqlite3` | Preferencias de estilo, índice de proyectos, progreso y contadores. |
| `proyectos\` y `avances\` | Archivos creados, fichas con los pedidos y propuestas para reanudar trabajo. |
| `runs\` y `descargas.json` | Registros del control de pantalla y datos para comprobar descargas. |

Las conversaciones de la barra lateral duran hasta cerrar la ventana. Los proyectos guardados permanecen en disco. Los archivos descargados por el navegador van a **Descargas** si mantienes esa carpeta como destino.

La voz se instala en `%LOCALAPPDATA%\Lumbre\Voz-v1`. Para localizar los modelos de chat, revisa **My Models** en LM Studio. [Descargar modelos y elegir su carpeta](https://lmstudio.ai/docs/app/basics/download-model).

**Privacidad.** Al desinstalar Lumbre se conservan el perfil y la voz. Para hacer una copia de tus proyectos y ajustes, cierra Lumbre y respalda `.lumbre` en un lugar privado. Evita publicar esa carpeta o adjuntar registros sin revisarlos.

Más detalles en la [guía de funciones](LEEME.md).
