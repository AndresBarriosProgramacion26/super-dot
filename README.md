# Super Dot

Asistente personal de código abierto, en español y pensado para uso individual. Con una sola interfaz puedes cambiar de IA, continuar la conversación de cada proveedor y guardar pendientes con fecha opcional.

[Prueba la demo sin claves](#primer-arranque) · [Tu primera contribución](https://github.com/AndresBarriosProgramacion26/super-dot/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22) · [Hoja de ruta](ROADMAP.md)

## Por dónde empezar

- **Pruébalo:** la demo local de la versión web permite usar un chat simulado y guardar pendientes sin iniciar sesión. No necesita claves ni pago.
- **Ayuda con una tarea concreta:** comprueba [un pendiente con fecha al recargar](https://github.com/AndresBarriosProgramacion26/super-dot/issues/2), mejora [el mensaje cuando falla el chat](https://github.com/AndresBarriosProgramacion26/super-dot/issues/6) o ayuda con [la guía de pruebas sin claves](https://github.com/AndresBarriosProgramacion26/super-dot/issues/1). Revisa primero que la tarea siga libre. La [guía para contribuir](CONTRIBUTING.md) explica cómo probar y enviar el cambio.
- **Sigue el escritorio:** el [prototipo de Windows y Linux](https://github.com/AndresBarriosProgramacion26/super-dot/pull/66) sigue en borrador. La persistencia local se probó en Linux; Windows sigue pendiente de verificación y aún no hay instaladores.

## Primer arranque

Con Python 3.11 o superior, sin instalar paquetes de Python:

```sh
python3 server.py
```

En Windows también puedes usar `py -3 server.py`. Abre **http://127.0.0.1:8765** en el mismo equipo. El modo Demo no pide claves ni usa IA; permite probar el chat y los pendientes. El historial y los pendientes se guardan en disco. No expongas el servidor a Internet: no tiene cuentas multiusuario.

## Proveedores

| Opción | Variables de entorno antes de arrancar | Cómo funciona |
|---|---|---|
| Demo | Ninguna | Local, gratis y sin IA. |
| Ollama | `SUPERDOT_OLLAMA_MODEL` | Usa un modelo ya disponible en tu [Ollama local](https://docs.ollama.com/api/chat). No requiere una clave ni una API en la nube. |
| Gemini | `SUPERDOT_GEMINI_MODEL`, `SUPERDOT_GEMINI_KEY` | Usa la [API oficial de Google](https://ai.google.dev/gemini-api/docs/openai). Consulta [qué modelos tienen nivel gratis](https://ai.google.dev/gemini-api/docs/pricing) y los límites de tu cuenta antes de usarla. |
| API compatible | `SUPERDOT_API_MODEL`, `SUPERDOT_API_BASE_URL`, `SUPERDOT_API_KEY` | Usando una API que implemente `/chat/completions`, por ejemplo la [API de OpenAI](https://platform.openai.com/docs/api-reference/chat/create), con URL base `https://api.openai.com/v1`. |

En Bash, por ejemplo, `SUPERDOT_OLLAMA_MODEL="nombre-del-modelo-local" python3 server.py`. En PowerShell, establece la variable con `$env:SUPERDOT_OLLAMA_MODEL = "nombre-del-modelo-local"` y luego ejecuta `py -3 server.py`. Puedes activar los tres proveedores a la vez y elegirlos en pantalla.

Las claves deben quedarse en el entorno del servidor. No las pongas en el código, no las envíes por chat y no uses las contraseñas o cookies de tu navegador. Iniciar sesión con correo en el portal de un proveedor no equivale a conectar su API. Esta versión no implementa OAuth. [ChatGPT Plus y la API de OpenAI se facturan por separado](https://help.openai.com/en/articles/9039756-managing-billing-for-chatgpt-and-the-api-platform). No se activa ningún proveedor externo por defecto.

## Filtrar pendientes

En **Mis pendientes**, selecciona **Todos**, **Abiertos** o **Completados**. El contador sigue indicando cuántos pendientes abiertos hay en total. Combina el estado con **Periodo de los pendientes → Próximos 7 días** para ver desde hoy hasta seis días después, según la hora local del navegador. Esta vista no muestra pendientes sin fecha. Si no hay coincidencias, selecciona **Ver todos** para quitar el estado, el periodo y la búsqueda. Busca por título sin distinguir mayúsculas; para borrar solo la búsqueda, pulsa **Escape** en el campo o usa **Borrar búsqueda de pendientes**. Los filtros no cambian los datos ni la copia descargable. Los pendientes abiertos con una fecha que ya pasó muestran **Vencido** en la lista, sin programar alertas ni cambiar su estado.

## Editar un pendiente

En **Mis pendientes**, elige **Editar** junto a la tarea. Puedes cambiar el título o la fecha y hora, o usar **Quitar fecha**. **Guardar** conserva el estado de completado; **Cancelar** o **Esc** dejan el pendiente como estaba. Los cambios quedan en el mismo archivo local.

En **Editar** también puedes elegir prioridad alta, normal o baja. Los pendientes anteriores tienen prioridad normal. **Por prioridad** ordena los resultados de la búsqueda y los filtros sin cambiar el orden original entre empates. Las copias JSON guardan las prioridades explícitas y admiten copias anteriores que no las incluyen.

## Programar un recordatorio local

Usa **Descargar resumen de recordatorios** para guardar un JSON con los cuatro conteos, incluso los ceros. Resume toda la lista, no solo lo filtrado, y no contiene títulos, fechas, identificadores ni datos de cuenta.

Escribe el aviso y su fecha en **Recordatorios locales**. Puedes cancelar uno que siga programado o pausado. El servidor registra la entrega a la hora indicada incluso con la pestaña cerrada, mientras siga encendido. Si estuvo apagado, registra como máximo un aviso pendiente por recordatorio al reiniciar. Vuelve al tablero para ver el recibo, con la hora programada y la hora real. No usa IA ni envía notificaciones del sistema o correo. La copia JSON de chats y pendientes todavía no incluye recordatorios.

Puedes programar un aviso **Una vez**, **Diaria** o **Semanal**. Las repeticiones
conservan la hora de la primera fecha y, en modo semanal, su día de la semana en
la zona IANA indicada (por ejemplo, `America/Bogota`). El servidor necesita los
datos de zonas horarias del sistema. Si una hora se repite, el aviso usa el
primer instante. Si no existe por un cambio de hora, se desplaza por la duración
del salto ese día y después vuelve a la hora habitual.

**Pausar** conserva la zona, la hora de la serie y el último recibo, incluso
tras reiniciar. **Reanudar** programa el primer aviso futuro conservando el
calendario de la serie y omitiendo los avisos vencidos durante la pausa.
Si coincide con un vencimiento, se conserva el recibo si el programador ya lo
guardó. Si la pausa se guarda primero, ese vencimiento no genera recibo.

Abre **Historial de avisos** en una serie para ver hasta diez recibos, del más
reciente al más antiguo, con la hora planificada y la hora de registro. Los
avisos omitidos no generan recibos. El estado anterior solo muestra el último
recibo que conservaba. El historial queda en el archivo local de estado.

Al recuperar un aviso vencido, Super Dot calcula el siguiente vencimiento futuro
sin reproducir los avisos omitidos. El recibo distingue la fecha programada del
último aviso, la hora en que se registró y la próxima fecha. Se guardan juntas en
una sola escritura. Cancelar detiene las entregas futuras.
Usa una sola instancia del servidor por archivo de estado.

**Estado de recordatorios** filtra programados, pausados, entregados y cancelados.
**Buscar recordatorio** encuentra texto literal en el título sin distinguir
mayúsculas. Puedes usar los dos controles juntos; ninguno modifica horarios,
recibos ni el estado guardado. El total general sigue visible aunque filtres. Si hay más de 20 coincidencias, usa **Recordatorios anteriores** y **Recordatorios siguientes**. Cambiar los filtros vuelve a la primera página; navegar no guarda ni consulta datos.

## Exportar una copia local

En **Exportar datos → Descargar JSON** puedes guardar una copia de todas las conversaciones y pendientes conservados. No contiene la configuración ni las claves del servidor, pero sí el texto que escribiste y las respuestas guardadas: almacénala en privado y revísala antes de compartirla. Para recuperarla, abre **Restaurar una copia local**, selecciona el JSON de hasta 16 MB y revisa los conteos. Solo **Reemplazar chats y pendientes** aplica la copia; no combina listas ni cambia recordatorios o proveedores. Si hubo cambios entre la vista previa y la confirmación, vuelve a seleccionar el archivo. Una copia inválida o cancelada no modifica nada.

## Datos y alcance

- Cada proveedor recibe solo sus mensajes recientes. Ninguno recibe tus pendientes. No se cambia de proveedor automáticamente.
- Se conservan hasta 200 mensajes en total y 500 pendientes. El archivo local `superdot-data/state.json` no se cifra; haz copia si lo necesitas y no lo subas a Git. `SUPERDOT_STATE_PATH` permite cambiar su ubicación y `SUPERDOT_PORT` cambia el puerto.
- Las fechas de los pendientes son referencias; programa los avisos en **Recordatorios locales**. La app no usa el correo, no ejecuta comandos y no realiza escrituras externas. En Android la interfaz cabe en pantalla pequeña, pero no es un instalador móvil ni un servicio alojado.
- El servidor solo acepta conexiones de la propia máquina. Para conectarlo desde otro equipo haría falta añadir autenticación y un despliegue seguro antes de abrir el acceso.

## Consulta pública de YouTube

Prueba `@superdot-demo` en el formulario de YouTube para ver un resultado ficticio local.
Para habilitar la consulta real, configura `SUPERDOT_YOUTUBE_API_KEY` en el entorno
del servidor con una clave restringida a YouTube Data API v3 y reinicia Super Dot.
Marca **Consultar YouTube en vivo** y envía el formulario explícitamente. La consulta
usa cuota de [YouTube Data API](https://developers.google.com/youtube/data/reference/rest/v3/channels/list) y solo muestra nombre, ID y enlace del canal público.
La clave va en una cabecera de la solicitud del servidor a Google. El resultado
no se guarda en el historial ni en las guías.

## Consulta de canales de Discord

Prueba el ID ficticio `123456789012345678` para usar Demo. Para habilitar la consulta
real, configura `SUPERDOT_DISCORD_BOT_TOKEN` y `SUPERDOT_DISCORD_CHANNEL_IDS`
en el entorno del servidor y reinicia Super Dot. La segunda variable contiene
IDs de canales separados por comas. Incluye solo canales de servidor que hayas
autorizado para tu bot y a los que este ya tenga acceso. Los hilos quedan fuera
de este flujo. Después marca **Consultar Discord en vivo** y envía el ID de forma
explícita. Solo se muestran nombre, ID y tipo. El token y los resultados se
mantienen fuera del historial y de las guías.

## Memoria local

En **Memoria local → Mis notas** puedes guardar hasta 100 notas, buscar por
título o texto y eliminarlas. Cada nota admite 120 caracteres de título y
2000 de texto. Usa datos ficticios. Las notas se guardan en texto plano en
un archivo junto al estado (por defecto, superdot-data/state.json.notes.json).
Los respaldos de chats y pendientes dejan las notas fuera y la restauración
conserva las que ya están guardadas. La búsqueda se realiza en el navegador
y las notas quedan fuera del historial y de las solicitudes a modelos.

Referencias de diseño: [guardado de observaciones de Engram](https://github.com/Gentleman-Programming/engram/blob/f575a0bbf96fb61a01fa94e8f59642d67cdc544c/internal/store/store.go#L4648-L4673)
y [límites de memoria de Hermes Agent](https://github.com/NousResearch/hermes-agent/blob/940060cf23c610867659c6ffbf26f300daa0435f/tools/memory_tool.py#L38-L61).
La implementación de Super Dot es propia y no requiere instalar esos agentes.

## Herramientas y guías locales

**Consultar GitHub** busca por `propietario/repositorio` en la [API oficial de repositorios públicos](https://docs.github.com/en/rest/repos/repos#get-a-repository). Es de solo lectura, no pide cuentas ni tokens y solo envía ese identificador a GitHub. No consulta archivos, historial privado ni permisos de una cuenta. GitHub puede limitar las peticiones sin autenticación.

Tras una consulta correcta, **Guardar como guía local** almacena el identificador de la herramienta y del repositorio para reutilizarlo. No almacena texto de GitHub, claves ni instrucciones externas. Puedes eliminar cada guía; reutilizarla solo rellena el formulario y requiere pulsar **Consultar** de nuevo. Las guías no forman parte de la copia de chats y pendientes.

**Revisar o editar una guía** permite cambiar su título, los pasos del catálogo y el criterio de comprobación. Si cambias el repositorio, debes verificarlo explícitamente antes de guardar el nuevo destino. Se conservan las guías anteriores. Abrir o reutilizar una guía no ejecuta la consulta ni concede permisos. No pegues claves ni datos privados en el texto de una guía.

**Ensayar una acción de escritura** usa un buzón ficticio. Escribe datos de prueba, revisa el destino y la nota, y elige confirmar, editar o cancelar. Confirmar genera un recibo simulado: no envía nada ni guarda la nota. La vista previa dura cinco minutos; otra vista previa o reiniciar el servidor la invalida. Si caduca o cambia, se conserva el borrador para revisarlo de nuevo.

En **Herramientas y guías → Previsualizar una guía SKILL.md** puedes pegar
una guía o elegir un archivo UTF-8 de hasta 64 KiB. La vista previa muestra
el texto literal sin guardarlo, enviarlo al chat ni abrir sus enlaces.
Admite el encabezado delimitado por tres guiones con los campos name y
description de una línea. Los demás campos quedan fuera de la vista previa.
El cuerpo Markdown se muestra sin renderizar. Usa datos ficticios.

Esta es la base de un catálogo de herramientas y de guías reutilizables, no autoentrenamiento del modelo. Un soporte futuro de [MCP](https://modelcontextprotocol.io/docs/getting-started/intro) conectaría herramientas explícitamente habilitadas; una guía es un procedimiento local, no un permiso para actuar. Las guías aún se limitan a GitHub. La navegación de sitios nuevos todavía no está conectada. No se intenta eludir verificaciones de sitios.

## Verificar

```sh
python3 -m unittest -v
node --check app.js  # opcional, si tienes Node.js
```

La suite no necesita cuentas ni hace cargos: simula las APIs y verifica persistencia, privacidad y errores. Licencia [MIT](LICENSE).

## Cuenta de GitHub y próximas mejoras

Para conectar una cuenta, un administrador local configura
`SUPERDOT_GITHUB_APP_CLIENT_ID` con el Client ID de una GitHub App que tenga
habilitado el flujo de dispositivo. Desde **Iniciar autorización**, abre la
página oficial de GitHub e introduce el código mostrado. Después pulsa
**Comprobar autorización**. La lectura actual verifica solo el nombre de usuario.
Super Dot mantiene una sesión por servidor, en memoria, que caduca y se pierde
al reiniciar. **Desconectar de Super Dot** borra la sesión local. La autorización
remota se gestiona en la configuración de GitHub.

[Documentación de autorización de GitHub Apps](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-a-user-access-token-for-a-github-app)

1. Catálogo local con capacidades, requisitos y estado.
2. Autorización oficial de una GitHub App mediante código de dispositivo.
3. Lectura autorizada de identidad, instalaciones personales activas y repositorios propios visibles para la GitHub App.
4. Desconexión local y caducidad de la sesión.
5. Identidad de Discord mediante OAuth oficial con el alcance `identify`.
6. Revisión de permisos e instalación oficial del bot como paso separado de la identidad de Discord.
7. Interfaz extensible para conectores con capacidades declaradas.
8. Estudio de documentación oficial para proponer borradores declarativos.
9. Revisión humana explícita antes de activar un conector.
10. Pruebas simuladas y diagnóstico por conector.

Los puntos 5–10 son trabajo futuro. Para Discord se prevén OAuth y un bot
oficial, sin copiar sesiones ni automatizar cuentas personales. Los borradores
tratan las páginas como datos y requieren revisión antes de cualquier
activación, instalación, acceso a credenciales o ejecución.

### Repositorios propios

En **Repositorios propios autorizados**, consulta las instalaciones y elige una
para ver los repositorios visibles. Puedes elegir todos tus repositorios o
repositorios seleccionados al instalar la GitHub App en GitHub. Autorizar tu
identidad y configurar la instalación son pasos separados. Super Dot muestra la
selección devuelta por GitHub y solo incluye la primera página de hasta 25
elementos de cada listado. Filtra cuentas de organizaciones y de otros dueños.

La consulta pública de metadatos sigue disponible sin cuenta. La lectura pública
de archivos se reserva para otra entrega. El código público está sujeto a su
licencia. Analizarlo para preparar sugerencias no instala ni ejecuta código.

### Borradores declarativos de conectores

El catálogo local contiene la especificación ficticia **Agenda Demo v1**.
Busca por el nombre o por la referencia exacta
`https://docs.agenda-demo.example/v1/conector`. La referencia identifica la
fuente y el catálogo funciona sin consultarla por red. Declara el dominio
ficticio `api.agenda-demo.example`, dos operaciones rutinarias y sus permisos
propuestos: listar eventos (`events:read`) y consultar disponibilidad
(`availability:read`). Las escrituras y el acceso a cuentas reales quedan fuera.

Cada borrador tiene ID y revisión propios. Guarda las actividades elegidas,
revisa el alcance y confirma la simulación. Guardar una edición vuelve a dejar
el borrador sin aprobar. Puedes consultar el estado guardado y revocar una
aprobación. La decisión queda registrada localmente y no activa un conector.

### Leer un README público

Usa **Leer un README público de GitHub** con `propietario/repositorio` o
`https://github.com/propietario/repositorio`. El servidor llama al endpoint
público de README sin credenciales, rechaza redirecciones y limita la respuesta
a 64 KiB. La vista muestra hasta 8.000 caracteres de texto UTF-8 y un enlace
a la fuente. No guarda el documento en el historial ni lo envía al modelo.
Consulta la licencia antes de reutilizar su contenido.

**Ejemplo local de Pulso QA** ofrece una guía breve fijada a partir del
[README público de Pulso QA](https://github.com/AndresBarriosProgramacion26/pulso-qa#readme).
Abrir el ejemplo no consulta GitHub.

### Búsqueda de fuentes públicas

**Buscar fuentes públicas** consulta Wikipedia o Wikivoyage en español.
Cada búsqueda envía únicamente la consulta a la fuente seleccionada y muestra
hasta cinco resultados con título, extracto en texto y un enlace por ID
de página. El resultado queda en la vista y no se guarda ni se envía a la IA.
La cobertura se limita a esas fuentes. Demo usa ejemplos ficticios en local,
por ejemplo al buscar `jardín`.

La consulta admite de 2 a 100 caracteres. Cada respuesta se acota a 64 KiB,
con un timeout de 5 segundos de socket y sin seguir redirecciones.
[Referencia oficial de MediaWiki Search pages](https://www.mediawiki.org/wiki/API:REST_API/Reference#Search_pages).

**Redes con proxy:** estas dos lecturas usan conexión directa por defecto.
Si administras el servidor y la red requiere su proxy HTTPS de confianza,
ejecuta `SUPERDOT_PUBLIC_SYSTEM_PROXY=1 python server.py`. Se usa el proxy
ya configurado en el entorno del proceso y solo para el lector de README
y las búsquedas de Wikipedia/Wikivoyage. Ese proxy puede ver las consultas o
los repositorios públicos que envíes. No cambia el navegador aislado, las
cuentas ni los modelos; no sigue redirecciones ni desactiva la verificación
HTTPS. No pegues credenciales en la interfaz.

La comprobación en vivo es opcional: `python tests/smoke_public_live.py`
usa únicamente consultas públicas fijas, sin transmitir conversaciones ni
credenciales de la aplicación. En una red que requiera su proxy, aplica el
mismo ajuste al comando. Las pruebas habituales siguen usando datos ficticios.


El catálogo también incluye **GitHub público**, una ficha estática v1 revisada
el 17 de diciembre de 2026. Contiene los métodos y la evidencia oficial para
[leer metadatos públicos](https://docs.github.com/en/rest/repos/repos#get-a-repository)
y [leer un README público](https://docs.github.com/en/rest/repos/contents#get-a-repository-readme).
Elige el nombre de la ficha o pega uno de esos enlaces exactos para ver la
evidencia y guardar un borrador. La ficha describe lectura pública sin
credenciales. El estudio no verifica disponibilidad en vivo y requiere
revisar la documentación antes de cualquier implementación futura.
La aprobación local solo registra el alcance simulado.

### Pestañas aisladas de Chromium

Esta función opcional abre páginas ficticias del proyecto en pestañas reales
de un Chromium sin ventana. El panel muestra el título y el ID de cada
pestaña y permite cerrarlas o terminar la sesión.

1. Instala Playwright para Python y su Chromium con `python -m playwright install chromium`.
2. Configura `SUPERDOT_BROWSER_DEMO=1` en el entorno del servidor y reinicia Super Dot.
   Si administras tu propio Chromium, puedes indicar su binario mediante
   `SUPERDOT_DEMO_CHROMIUM`.
3. Elige una página ficticia y pulsa **Abrir pestaña Demo**.

Se ejecuta con el sandbox de Chromium activo y un contexto efímero sin red.
Solo se sirven las páginas fijas desde memoria. Hay un máximo de tres pestañas.
Cerrar la última pestaña, cerrar la sesión o detener el servidor libera el
contexto y el navegador. La función permanece desactivada por defecto y
Playwright es independiente de las funciones básicas de Super Dot.

**Buscar en una conversación:** el campo sobre el chat busca texto sin distinguir mayúsculas, solo en el motor seleccionado. Usa **Limpiar búsqueda** o Escape para volver a ver todo. Cambiar de motor borra la búsqueda. No modifica el historial, lo que recibe el proveedor ni las copias descargadas.
