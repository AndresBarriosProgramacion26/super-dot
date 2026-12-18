# Demo de escritorio de Super Dot

Prototipo en español para Windows y Linux. Usa una conversación simulada,
pendientes y una lista de recordatorios de ejemplo. Usa datos ficticios. Los
cambios de esta sesión se pierden al cerrar y los recordatorios no emiten avisos.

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
funciona sin puente al proceso principal, servidor Python, cuentas ni acceso
a los datos de la aplicación web.
