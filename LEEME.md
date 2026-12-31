# Lumbre para Windows

[Guía rápida para configurar tu modelo y localizar tus datos](GUIA-RAPIDA.md)

Abre **Lumbre** desde el acceso del escritorio o ejecuta **LumbreActual.exe** en la carpeta de instalación. Si usas el código fuente, abre **Lumbre local.bat**. El lanzador abre la ventana de Lumbre y recupera la instancia existente si ya estaba abierta. El chat y cada tarea se ejecutan mediante servicios locales. En el panel izquierdo, un punto verde indica que el servicio respondió. El botón de actualización vuelve a comprobar ambos servicios.

## Actividad, memoria y recursos

Al empezar una tarea compatible, Lumbre muestra el paso en curso y la comprobación pendiente. Pasa el puntero sobre la tarjeta de actividad para ver la lista. En el controlador visual, el contador indica turnos de observación disponibles. **Pausar** se aplica entre pasos seguros. Si ya se está generando código o guardando un archivo, espera a que termine esa operación. **Reanudar** continúa desde ahí. **Cancelar** detiene el trabajo pendiente y conserva los archivos que ya se verificaron. Durante el control del escritorio usa la tecla **Pausa** si tu teclado la tiene. Tomar el ratón o escribir en otra ventana puede detener la tarea por seguridad. Esc dos veces sigue disponible.

**Memoria** muestra proyectos, estado, estilo y resultados acumulados. La base local %USERPROFILE%\.lumbre\memoria.sqlite3 contiene identificadores, progreso y contadores. Excluye grabaciones, capturas, texto de las consultas y autorizaciones. Los pedidos de proyecto siguen en la ficha del propio proyecto. Los cambios de modelo mantienen la memoria compartida. En Chat escribe «Recuerda mi estilo breve», «Recuerda mi estilo paso a paso», «Recuerda mi estilo con ejemplos» o «Recuerda mi estilo normal». Haz clic derecho sobre **Memoria** para borrar el índice y el estilo sin eliminar los proyectos ni los perfiles.

Lumbre aprovecha las correcciones verificadas para reforzar indicaciones sobre firmas, tipos y casos límite. Si una aplicación tarda en abrirse con frecuencia, amplía el plazo de comprobación en los siguientes intentos. Estas reglas dejan intactos los pesos del modelo. Cada tarea vuelve a comprobar las ventanas y los permisos.

Al abrir una aplicación desde Buscar, Lumbre puede esperar hasta 12 segundos para verificar la ventana y hasta 24 segundos para Arduino IDE. Solo reintenta una vez si el resultado sigue visible y sin cambios, y no detecta procesos de esa aplicación. Si la apertura sigue pendiente o cambia el foco, evita otro clic. En tareas visuales de apertura también espera un cambio de ventana antes de solicitar otra acción.

En proyectos se seleccionan hasta tres indicaciones según el lenguaje y el archivo. El código de evaluación está en ensayo_transferencia.py. Los resultados de cada equipo son privados.

**Juego** reduce el contexto previsto a 4096 tokens cuando cabe la respuesta configurada, reduce la frecuencia de lectura y limita la captura del controlador visual a un fotograma por segundo. Al preparar una tarea, Lumbre estima la memoria de vídeo disponible con la herramienta local de NVIDIA y puede reducir el contexto sin modificar los máximos guardados en Configuración. Reserva espacio para la respuesta. Las cargas nuevas de Lumbre solicitan a LM Studio la descarga del modelo tras 90 segundos de inactividad en Juego y 300 en uso normal. Una instancia ya cargada con el mismo contexto conserva su plazo anterior. El acceso a la memoria y el chat sigue siendo local.

Prueba «¿Qué ventana está activa?» o «Lee el texto visible» con la ventana que te interesa detrás de Lumbre. Para leer, se consultan los controles de Windows y, si hace falta, el reconocimiento óptico de texto de la ventana. Si no dan una lectura útil, puede intervenir el modelo visual. Lumbre detiene esta lectura cuando detecta un campo protegido o un cambio de ventana. Evita mostrar información sensible. La observación termina al acabar la tarea.

## Laboratorio de Python

En **Proyectos**, pide «Crea un proyecto desde cero en Python para calcular el área de un triángulo con base y altura positivas. Incluye pruebas». Revisa el plan, pulsa **Crear archivos** y espera a que termine. En un proyecto modular completo con pruebas.py aparece **Probar y corregir**. También puedes escribir «Probar proyecto» seguido del identificador.

El laboratorio pide autorización por separado. Ejecuta las pruebas de lógica en Python para WebAssembly en un proceso temporal. Los módulos entran en memoria y el único directorio montado es la biblioteca estándar de ese intérprete, de solo lectura. Cada ejecución tiene 14 segundos, 128 MiB de memoria lineal y un presupuesto de instrucciones. El laboratorio carece de acceso a tus carpetas, red y dispositivos. No admite pruebas que requieran Windows, servicios externos, archivos de trabajo, Arduino o Java.

Además de las pruebas del proyecto, Lumbre comprueba en memoria la primera lectura de un CSV o JSON ausente cuando el módulo ofrece leer y guardar. Para una única operación con límites enteros explícitos en todos sus parámetros y rechazo con ValueError, también prueba una fracción y un valor inferior al mínimo por parámetro. Estas comprobaciones se agregan a la copia temporal de las pruebas.

Lumbre agrupa las pruebas por tarea. En proyectos Python modulares puede comprobar por separado los ejemplos explícitos, la lectura inicial, el guardado, cada resumen por grupo y la conexión del menú. Corrige las tareas fallidas cuando puede identificar su módulo o función. Después de cada cambio vuelve a ejecutar las mismas pruebas y comprueba que las ya aprobadas sigan pasando. Puede pedir al modelo una función de reemplazo que conserve su firma.

Si todas las pruebas pasan, guarda una revisión en otra carpeta. Si una dependencia sigue fallando o falta evidencia para corregirla, conserva el original y muestra las tareas pendientes. Algunas propuestas se guardan temporalmente en %USERPROFILE%\\.lumbre\\avances para volver a probarlas al reanudar. Los permisos se solicitan de nuevo. Revisa los requisitos y las pruebas antes de utilizar el proyecto fuera del laboratorio.

## Proyectos

Abre **Proyectos** y escribe tu objetivo. En **Chat** o en una **Llamada** puedes decir «Crea un proyecto en Python para registrar gastos por categoría en CSV y resumirlos por mes». Lumbre propone un plan con archivos, pasos y criterios de aceptación. Si faltan el objetivo o el lenguaje, pide una aclaración. Si aún faltan datos, deja la tarea en pausa. Puedes reformularla con un pedido completo.

1. Revisa la vista previa. Puedes añadir requisitos con «Agrega un filtro por fecha». El plan nuevo puede requerir un borrador del modelo. «Solo el plan» desactiva la creación.
2. Pulsa **Crear archivos** o di «Crea el proyecto». La ventana de confirmación permite revisar el alcance antes de guardar incluso con **Acceso completo**. La creación se realiza directamente en una carpeta nueva dentro de %USERPROFILE%\.lumbre\proyectos. El motor de proyectos no abre el editor, compila ni ejecuta el resultado.
3. Usa **Abrir carpeta** para revisar el código y LEEME.md. Los proyectos generados con el modelo incluyen REVISION.md con los requisitos y las pruebas pendientes.
4. Para volver a un proyecto, escribe «Mis proyectos» y luego «Revisa proyecto» o «Reanuda proyecto» seguido del identificador de 12 caracteres. Se verifican los archivos anteriores antes de escribir los restantes. Si se detecta una modificación, Lumbre conserva la versión encontrada y detiene el guardado. Deja intactos los archivos .lumbre.json y .paso-*.json si quieres continuar.

Las vistas previas pendientes se conservan en la sesión durante 15 minutos y dependen del modo, el modelo y los permisos. Los proyectos guardados permanecen en disco. Puedes cambiar de modelo al reanudar un proyecto modular guardado. Lumbre verifica los archivos existentes y continúa desde el paso pendiente con una autorización nueva. Los borradores no modulares requieren el modelo original.

Durante cada escritura Lumbre guarda una copia temporal .pendiente-N junto al proyecto. Si se interrumpe el guardado antes de registrar el paso, usa **Reanudar**. Lumbre comprueba la copia, conserva el archivo si es idéntico y recupera el contenido pendiente si aún no se escribió. Si has editado el archivo o la copia está dañada, se detiene para conservar tus cambios. La recuperación necesita el registro temporal y no reconstruye sesiones antiguas que carezcan de él.

### Crear desde cero

En **Proyectos**, pulsa **Desde cero** y completa el pedido sugerido. También puedes escribir o decir «sin plantillas» o «desde cero». Si ya ves el plan de una plantilla, el mismo botón vuelve a planificarlo sin usar sus archivos. No crea archivos hasta que apruebes la propuesta.

Prueba «Crea desde cero una app en Python para registrar préstamos de libros con título, persona y fecha, guardar en JSON y buscar por persona. Incluye pruebas». Puedes especificar campos, operaciones, formato y restricciones. Si falta el objetivo, Lumbre pide una aclaración. Si la respuesta sigue siendo vaga, deja el plan en pausa. Puedes concretarlo después con «Para registrar pedidos en JSON».

Antes de crear, puedes decir «Agrega pruebas», «Cambia CSV por JSON», «Mejor en Java» o «Perdón, sin exportar». Si hay dos formatos, nombra el que quieres reemplazar. El cambio de lenguaje afecta al plan pendiente. No transforma proyectos que ya estén en disco.

Lumbre prepara el plan en el equipo. Para Python divide el trabajo según el pedido. La lógica vive en logica.py, la entrada en principal.py y, si corresponde, los datos en datos.py y los filtros en consultas.py. Pide «incluye pruebas» si quieres pruebas.py. Puedes pedir «un solo archivo» para concentrar el código fuente en principal.py. La documentación va aparte.

El modelo local redacta los módulos necesarios. Lumbre comprueba sus importaciones, firmas y llamadas directas sin ejecutar el código. En proyectos de consola compatibles, construye la conexión entre registro, almacenamiento y consulta a partir de las funciones detectadas. Puede preparar agrupaciones simples por campo. Revisa el alcance de cada módulo y las pruebas antes de utilizar los archivos. Verificar los archivos no equivale a ejecutar las pruebas ni asegura que el modelo interpretó bien cada requisito.

### Tres programas de consola incluidos

- «Crea un proyecto en Python para cotizar marcos de ventanas con medidas en centímetros, precio por metro e IVA». Acepta metros, centímetros o milímetros. Calcula el perfil exterior de marcos rectangulares.
- «Crea un proyecto en Python para guardar gastos en CSV con resumen mensual por categoría». Valida importes y fechas y lee los registros anteriores.
- «Crea un proyecto de inventario en Python con entradas y salidas, historial JSON y exportación de existencias en CSV». Pensado para una persona. Los movimientos se registran por fecha. Se rechazan las salidas sin existencias.

Estas tres bases siguen disponibles y traen sus propias pruebas. Para Java 8 y Arduino, Lumbre prepara un único archivo fuente más la documentación. La revisión de Java comprueba la sintaxis y la de Arduino revisa la estructura básica del sketch. Si el primer borrador generado falla, el motor intenta corregirlo una vez. Si ambos fallan, el proyecto queda pendiente y se conservan los módulos ya verificados.

El analizador Java se carga desde las distribuciones locales de javalang 0.13.0 y six 1.17.0, con sus respectivas licencias incluidas en los archivos .whl de dependencias. No necesita un compilador de Java.

## Usar Lumbre

Para conversar sin pulsar el micrófono en cada turno, abre **Chat** y elige **Llamada** junto al micrófono. Espera a que aparezca **Escuchando**. Cada pausa de 1.5 segundos envía tu frase. La llamada sigue abierta aunque tardes en volver a hablar. La transcripción y las respuestas quedan en la conversación actual durante la sesión.

El micrófono se cierra mientras Lumbre piensa y habla. **Interrumpir** corta la respuesta para que puedas hablar antes. **Silenciar** y **Reactivar** controlan el micrófono con el botón o con F8. **Colgar** o Esc cierra la llamada. También puedes decir «termina la llamada» cuando esté escuchando. Las teclas funcionan con la ventana de Lumbre activa. Minimizar la ventana no cuelga la llamada.

Lumbre incorpora Whisper Small multilingüe para el dictado y las llamadas. Su configuración es fija e independiente de la selección del chat. Tras ejecutar **Preparar voz.bat**, el audio se procesa en la CPU o en una GPU NVIDIA compatible. No hay servidor de voz ni se envían grabaciones al modelo de conversación. El dictado puede funcionar con LM Studio cerrado. Durante una llamada, el modelo de chat local recibe la transcripción para responder y Windows lee la respuesta. También puedes dar órdenes de escritorio durante la llamada. Se pausa el micrófono durante una tarea y se reanuda al terminar la respuesta.

## Modelo y preprompts

Abre **Configuración** en la barra izquierda cuando no haya una llamada ni una tarea activa. El selector muestra los modelos de lenguaje instalados en LM Studio. El contexto se comparte entre las instrucciones, el historial y la respuesta. Los tokens de respuesta limitan la longitud del texto generado. **General** se combina con los perfiles aplicables. El punto naranja identifica un perfil personalizado. Puedes editar perfiles de varios modelos antes de pulsar **Guardar cambios** o Ctrl + S. **Cancelar** descarta la edición. **Restablecer perfil** recupera el texto inicial del perfil visible y requiere guardar. El nombre visible se aplica al chat y las llamadas. El programa y el acceso del escritorio se siguen llamando Lumbre.
La selección y los cambios se guardan en el equipo en %USERPROFILE%\.lumbre\perfiles.json. La siguiente escritura conserva una copia .bak. Evita guardar secretos allí. Al pedir una respuesta, el encabezado indica el modelo y los perfiles usados o identifica al controlador de Lumbre. La voz usa Conversación y Llamada. El dictado sigue usando Whisper Small. Lumbre organiza los pasos, las dependencias y las comprobaciones. El modelo elegido redacta texto y código y puede sugerir un plan complementario al personalizar Planificación. Qwen3 VL interpreta capturas cuando la tarea requiere visión. Con una GPU pequeña, Lumbre intercambia sus propias instancias inactivas de LM Studio si hace falta. Puedes notar una pausa en el primer turno tras el cambio.

Las tareas con pasos predeterminados, como abrir una página o revisar descargas, funcionan sin pedirle al modelo que decida los clics. Al personalizar sus perfiles específicos, Lumbre puede mostrar además una nota local del modelo. Los sitios, los archivos y los permisos se determinan a partir de la petición actual y los controles de la aplicación. El texto editable no sustituye la supervisión de las entradas ni las autorizaciones. La detección de una ventana o de una barra de direcciones depende del lector de Windows.

## Órdenes breves y tareas de varios pasos

* «Busca recetas de camarones». Si Lumbre pide el sitio, responde «YouTube». Para unir datos de dos turnos, Lumbre muestra la consulta completa y pide autorización. Si siguen faltando datos, detiene el intento. Puedes empezar de nuevo con una orden completa.
* «Busca origami en Google, luego lo mismo en YouTube y al final imágenes de grullas». Lumbre conserva el tema explícito al cambiar de sitio. También entiende «lo mismo en YouTube» justo después de una búsqueda individual verificada. Un «hazlo» aislado tras ejecutar o cancelar una tarea no debe repetirla.
* «Haz una guía de Python, busca tutoriales en Google y YouTube, luego imágenes de robots y al final haz una suma aleatoria en la calculadora». El plan admite hasta seis pasos en estas secuencias. Si algo falla, revisa el número del paso antes de volver a pedirlo. Las verificaciones de dirección, enlace de video visible y cálculo corresponden al controlador. Las guías son borradores del modelo local y pueden contener errores.
* «¿Qué modelo usas?». Lumbre consulta la selección y el estado de LM Studio. El reconocedor de voz es independiente.

Los datos de una aclaración se mantienen en memoria hasta el turno siguiente y caducan a los tres minutos. Al cambiar de conversación o de permisos, interrumpir o colgar se descartan. Las aclaraciones se distinguen de los permisos de Windows y de la confirmación de acciones. Al cerrar la aplicación termina la sesión.

## Elegir permisos

El botón **Permisos** está en la parte inferior izquierda. Elige un nivel para toda la sesión. Un nuevo inicio vuelve a **Solicitar aprobación**.

- **Solicitar aprobación** muestra la petición antes de iniciar cada tarea sobre el equipo, incluido abrir un sitio o mirar la pantalla.
- **Aprobar por mí** permite acciones habituales, como abrir la Calculadora o hacer clic. Pide permiso adicional para editar archivos, descargar o cuando identifica un riesgo.
- **Acceso completo** permite realizar las acciones ordinarias de escritorio, edición e internet bajo tu cuenta de Windows sin la confirmación inicial habitual. Las acciones sensibles, la revisión de los lotes y las barreras del sistema y del motor se mantienen. El selector no concede privilegios de administrador.

En Chat o Llamada usa órdenes concretas, como «Abre YouTube», «Haz clic en el botón Aceptar» o «Escribe hola en el Bloc de notas visible». Para interactuar con un programa ya abierto, déjalo justo detrás de Lumbre en la pantalla principal. La ventana se minimiza durante la captura y recupera su tamaño al terminar. Una conversación normal y las preguntas sobre capacidades no requieren compartir la pantalla. Las órdenes se detectan por expresiones en español. Si Lumbre no reconoce una, usa la pestaña Pantalla y selecciona Ejecutar.

En **Chat** y **Llamada**, prueba «Busca una foto de un colibrí en Google», «Abre YouTube y busca videos de carpintería» o «Hazme una guía para aprender Python y abre tutoriales en Google y YouTube». Las búsquedas abren páginas de resultados. Verificar la dirección no garantiza que la página haya cargado ni que un resultado sea el adecuado. Si la frase mezcla buscar y publicar, Lumbre pide que aclares la intención.

Lumbre identifica botones visibles de Windows y usa reconocimiento local de texto para leer la mejor coincidencia de Inicio. El cursor naranja muestra sus movimientos. Para navegar usa el navegador compatible que esté en primer plano o busca Chrome. Si Chrome muestra varios perfiles, elige el modo Invitado. En una pestaña nueva, comprueba la barra de direcciones antes de escribir y vuelve a leerla antes de pulsar Enter. La consulta sale a internet mediante el navegador. Una tarea puede detenerse si falta el control, si cambias el foco o si intervienes con el ratón o el teclado. El lector y el puntero se cierran al terminar. Los programas que abras con Lumbre se mantienen abiertos.

Para redactar, prueba «Escribe un ejemplo de Java que sume dos números» o «Abre Arduino IDE y programa el parpadeo del LED integrado sin compilar». El modelo local genera el borrador en el chat. Si pides escribir en el Bloc de notas o abrir Arduino para programar, Lumbre intenta crear y verificar una ventana nueva antes de escribir. Algunos editores no muestran el texto a Windows o abren una pestaña en la misma ventana. En ese caso el código queda disponible en el chat. La ruta de borrador no compila, ejecuta, guarda ni carga programas en una placa.

Las preguntas se distinguen de las órdenes por el texto reconocido. Los errores de dictado pueden iniciar una tarea equivocada, sobre todo en los modos automáticos. Elige Solicitar aprobación cuando haya ruido o información sensible en la pantalla.

- **Chat** permite conversar sin compartir la pantalla. Pulsa Enter para enviar o Mayús + Enter para escribir otra línea. Las conversaciones de la barra lateral se mantienen hasta cerrar la ventana.
- **Voz** se activa con el botón de micrófono o F8 mientras Lumbre tiene el foco. Espera a ver el nivel de entrada y deja 1.5 segundos de silencio al terminar. El dictado usa el micrófono predeterminado de Windows. Pulsa **Leer en voz alta** para escuchar las respuestas con la voz española instalada. En Chat, con la voz activada y la caja vacía, la frase se envía al terminar. En Pantalla y Descargas se puede corregir el dictado antes de pulsar Enter.
- **Pantalla** trabaja con la pantalla principal. Deja delante la ventana que usarás, vuelve a Lumbre y describe el objetivo y el resultado que esperas. Lumbre se minimiza al enviar. Oculta la información privada que no necesite ver. Cada tarea parte de una petición nueva. Para guardar, incluye la ruta completa del archivo si quieres que pueda verificar el texto en disco.
- **Descargas** trabaja con los enlaces directos visibles en una sola página de Chrome, Edge, Firefox o Brave. Deja la lista en la pantalla principal, con el navegador justo detrás de Lumbre. Usa una petición como «Descarga los 5 archivos .xlsx visibles». También puedes indicar un fragmento de nombre entre comillas. Al ejecutar, revisa la lista y marca los archivos antes del primer clic. El navegador usa su conexión habitual y debe guardar en la carpeta Descargas de Windows. No abras automáticamente los archivos descargados.

**Simular** permite ver un plan o una lista sin enviar entradas. En Pantalla y Descargas, elige **Ejecutar** para hacer cambios. La simulación se respeta en los tres niveles de permiso. Al terminar, se restablece Simular. La protección del controlador puede bloquear una acción o requerir una confirmación. Usa **Detener**, pulsa Esc dos veces durante una tarea de pantalla o cierra Lumbre. El indicador naranja solo recibe eventos de puntero ejecutados por la tarea y se apaga al cerrarse el proceso.

## Qué comprueba

La verificación del editor distingue enviar una tecla de comprobar un cambio. Para comprobar texto en disco se requiere un archivo de texto compatible, pequeño, con ruta absoluta dentro de la carpeta del usuario, cuyo título muestre el cambio de estado. Si falta evidencia, revisa el editor. Para trabajos importantes usa una copia.

Descargas revisa los enlaces visibles al iniciar y antes de cada clic. Se detiene ante homónimos, huecos en la numeración, cambios de página, un archivo existente sin identificar o una transferencia incompleta. Comprueba que el archivo se estabilice, descarta algunos formatos inválidos y registra huellas locales para reanudar una selección ya comprobada. Estas comprobaciones no certifican el origen ni la integridad de un archivo sin una referencia del proveedor. La aplicación no abre ni extrae los archivos.

Si hay más enlaces que los visibles, muestra el grupo que necesites en el navegador. No se desplaza automáticamente por la página. Los botones que generan descargas mediante JavaScript, enlaces sin nombre de archivo, ventanas emergentes y destinos con nombres cambiados pueden requerir intervención manual. Para un archivo dividido especifica el total y deja todas las partes a la vista. Si el navegador pide permiso o elige otra ubicación, detén el lote y comprueba los archivos antes de reintentar.

## Instalación local y pruebas

El lanzador de esta carpeta inicia **LumbreActual.exe**. La ventana actual lleva el título **Lumbre · Chat, voz y control**.
El controlador de pantalla utiliza la biblioteca de Freefall incluida en la distribución. El chat utiliza LM Studio en 127.0.0.1:1234. La instalación opcional de voz guarda en el perfil de Windows el entorno y el modelo [Whisper Small multilingüe para CTranslate2](https://huggingface.co/Systran/faster-whisper-small/tree/536b0662742c02347bc0e980a01041f333bce120). La aceleración opcional necesita un controlador NVIDIA compatible y suficiente memoria. El reconocimiento incorpora vocabulario de aplicaciones y correcciones de algunas variantes fonéticas en peticiones de navegación. El programa no realiza descargas de modelos durante el uso. Las acciones dirigidas al navegador pueden acceder a Internet. Los registros de actividad y las huellas de las descargas se guardan en la carpeta .lumbre del usuario. Los servicios que ya estaban en marcha se mantienen al salir.

Primero inicia Lumbre una vez y ciérrala. Desde PowerShell en esta carpeta puedes hacer las comprobaciones. Las pruebas de voz requieren preparar el componente opcional. Las visuales necesitan LM Studio y su modelo.

~~~powershell
$python = '.\motor-local\python.exe'
& $python -B lumbre.py --check
& $python -B -X utf8 -c "import sys,os,unittest;sys.path.insert(0,os.getcwd());unittest.main(module=None,argv=['u','discover','-p','pruebas*.py'])"
foreach($prueba in 'perfiles','permisos','llamada','dictado','orden-voz') {
    Start-Process -FilePath .\LumbreActual.exe -ArgumentList "--prueba-$prueba" -WindowStyle Hidden -Wait -PassThru
}
& $python -B ver_escena.py
& $python -B ensayo.py
& ".\Lumbre local.bat" --check
& "$env:LOCALAPPDATA\Lumbre\Voz-v1\motor\Scripts\python.exe" -I -B -u -X utf8 .\voz\reconocer.py --check
~~~

La batería usa carpetas temporales, enlaces de prueba y un servidor de bucle local. Las pruebas visuales usan el modelo real con imágenes de prueba y un editor aislado de la entrada de Windows. No prueban cada sitio ni cada editor real. La prueba manual separada probar_entrada.py mueve el ratón y escribe una letra en un campo temporal propio en Windows. Para recompilar el proyecto, cierra la ventana de Lumbre y usa el script compilar.ps1.
