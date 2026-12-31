# Lumbre v1.0.0

**[Guía rápida · Conecta tu IA local, prueba el chat y encuentra tus datos](GUIA-RAPIDA.md)**

Asistente de escritorio para Windows x64 con chat local, voz opcional, control visible del ratón y el teclado, descargas y proyectos.

El número de versión se define en VersionLumbre.cs. Se usa tanto en la ventana del instalador como en las propiedades de la aplicación y del instalador.

## Instalar

1. Si tienes **Instalar Lumbre.exe**, ábrelo. Es el instalador completo de la aplicación. Si obtuviste el código del repositorio, extrae la carpeta entera y ejecuta **Crear instalador.bat** para generarlo. La compilación usa las herramientas de .NET Framework y WPF de Windows.
2. Revisa el diagnóstico del equipo y pulsa **Instalar Lumbre**. El programa se instala para tu usuario en `%LOCALAPPDATA%\Programs\Lumbre`. El instalador comprueba el arranque antes de cambiar una instalación anterior. Conserva el instalador para reparar o desinstalar.
3. **Para usar el chat y la planificación con IA, instala [LM Studio](https://lmstudio.ai/download), ábrelo y descarga un modelo.** Selecciona el modelo en **Configuración** de Lumbre. Para las tareas que interpretan capturas, esta versión usa Qwen3 VL 4B, identificado en LM Studio como `qwen/qwen3-vl-4b`. Un modelo de texto por sí solo no sustituye esa función. Si falta el catálogo, comprueba que la herramienta de LM Studio esté en `%USERPROFILE%\.lmstudio\bin\lms.exe` y pulsa la flecha circular junto a **En este equipo**.
4. Si quieres dictado y llamadas, elige **Abrir el asistente de voz al terminar** o ejecuta **Preparar voz.bat** cuando Lumbre esté cerrada. Requiere Python 3.11 x64 con el lanzador py y pip. Selecciona CPU o NVIDIA CUDA 12. El asistente descarga bibliotecas y Whisper Small multilingüe. El modelo de voz se comprueba mediante SHA-256 y se guarda en el perfil local. Descargarlo y las bibliotecas de GPU puede requerir varios GB. Las llamadas usan también el modelo de chat y la voz de Windows.
5. Para probarlo, abre una conversación y pide una suma sencilla. Mantén **Solicitar aprobación** al aprender a usar el control del equipo. Consulta la [guía de funciones](LEEME.md).

También puedes abrir la carpeta de desarrollo con **Lumbre local.bat**. En la primera ejecución se extraen componentes y se compila la interfaz en esa carpeta. La opción `--check` comprueba el arranque. La carpeta instalada y el código del repositorio son distribuciones diferentes. Las instrucciones para desarrolladores de la guía se refieren al repositorio.

## Elegir un modelo

El instalador lee localmente el procesador, la compatibilidad con AVX2, la memoria física y disponible, la memoria gráfica dedicada y el disco de destino. Solo toma en cuenta el adaptador con más memoria dedicada. [Requisitos de LM Studio](https://lmstudio.ai/docs/app/system-requirements).

Las cifras Q4 y Q8 indican tamaños orientativos para modelos densos con contexto de 4.096 tokens. La estimación usa 0,64 y 1,08 GiB por cada mil millones de parámetros respectivamente. Reserva para el sistema el mayor de 4 GiB o el 25 % de la RAM y otros 1,5 GiB para el motor. En la GPU descuenta el mayor de 1,75 GiB o el 20 %. Son presupuestos independientes calculados con la memoria total. Revisa la RAM libre antes de cargar. La arquitectura, otras aplicaciones, la voz, la visión y el contexto pueden cambiar el consumo. No garantiza una determinada velocidad ni un máximo exacto.

**Estimar modelos instalados** consulta hasta doce modelos locales con la [estimación de LM Studio](https://lmstudio.ai/docs/cli/local-models/load) sin cargar sus pesos. El instalador verifica la identidad del modelo que devuelve la herramienta. Si el consumo estimado supera la memoria gráfica disponible, prueba un modelo menor o una configuración que use RAM.

## Datos y mantenimiento

- El instalador incluye el motor de control, la interfaz, el laboratorio y las plantillas. La biblioteca de Freefall se incluye con [su licencia MIT](componentes/LICENCIA-Freefall.txt). Python, las bibliotecas de terceros y el [laboratorio](componentes/Laboratorio.md) conservan sus respectivos avisos dentro de los paquetes.
- LM Studio y los pesos de los modelos se obtienen por separado. La instalación básica funciona sin descargar modelos. La preparación de voz, el sitio de LM Studio y las tareas web sí requieren Internet.
- El perfil `%USERPROFILE%\.lumbre` contiene información privada como memoria, preferencias y proyectos. La instalación de voz reside en `%LOCALAPPDATA%\Lumbre\Voz-v1`. Se conservan al desinstalar la aplicación. El instalador no recoge información del hardware para enviarla a un servidor.
- Para compartir la aplicación basta con enviar el instalador. Para compartir el código, utiliza la carpeta fuente limpia. Evita compartir tu perfil, la instalación en uso o los resultados de pruebas. El repositorio admite solo los archivos previstos por la lista de inclusión de Git.
- El ejecutable generado no está firmado digitalmente. No contiene una clave de firma. El archivo SHA256SUMS.txt permite comprobar la copia suministrada. Si recompilas, se genera un ejecutable distinto y debes calcular su nueva suma.
- Las pruebas automáticas están en los archivos pruebas*.py. Los ensayos manuales pueden usar el escritorio, abrir programas, descargar datos o utilizar modelos locales. Revísalos antes de ejecutarlos.
