# Demo de escritorio de Super Dot

Prototipo en español para Windows y Linux. Usa una conversación simulada,
pendientes y una lista de recordatorios de ejemplo. Usa datos ficticios. Los recordatorios no emiten avisos.

## Arranque

Con Node.js 22.12 o posterior y npm, desde la raíz del repositorio:

~~~sh
cd desktop
npm ci
npm start
~~~

La instalación y la primera obtención del binario oficial de Electron necesitan
Internet. La demo funciona sin Internet una vez disponible el binario. En Linux
se requiere un entorno compatible con el sandbox de Chromium para el usuario
actual y las bibliotecas gráficas habituales de Electron. En Windows, usa una
sesión de escritorio normal. El prototipo no necesita permisos de administrador.

## Prueba local

Desde desktop, ejecuta 'npm test' en una sesión gráfica. En Linux también
puedes intentar 'SUPERDOT_HEADLESS=1 npm test' en un entorno sin pantalla. La
prueba abre la app real, usa teclado y comprueba el bloqueo de navegación,
ventanas nuevas y solicitudes a un servidor temporal en loopback.

La ventana carga tres recursos locales de una lista fija mediante
superdot://demo. El renderer usa sandbox y aislamiento de contexto. La demo
usa IPC limitado al control de energía, sin servidor Python, cuentas ni acceso
a los datos de la aplicación web.

## Datos de la demo

El chat, pendientes y recordatorios se guardan en el perfil local de Electron.
No se sincronizan ni se cifran por esta app. No ingreses datos reales o secretos.
Una copia corrupta o de formato desconocido se conserva; la demo avisa y funciona
en modo temporal. Si falla una escritura se conserva la última copia válida.
No comparte datos con la app web ni concede acceso a archivos o red al chat.

## Mantener despierto

El botón empieza apagado. Mientras esté activo, Electron pide al sistema evitar
la suspensión automática de la aplicación. La pantalla puede apagarse. El sistema
puede suspender el equipo igualmente. La detección de batería depende del equipo
y del sistema. Si se informa el paso a batería se libera la solicitud y volver a
enchufar no la reactiva. También se libera al apagar el control, recargar o salir.
No inicia trabajo en segundo plano ni recupera tareas al despertar.
Pruebas simuladas desde desktop: `node --test awake.test.cjs`.
