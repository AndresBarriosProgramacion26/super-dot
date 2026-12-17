# Cómo contribuir a Super Dot

Super Dot es un asistente local. No necesitas una cuenta de IA ni claves para probarlo o aportar.

## Elige un primer cambio

- Mira las [tareas abiertas](https://github.com/AndresBarriosProgramacion26/super-dot/issues). La etiqueta `good first issue` indica tareas acotadas para empezar.
- Si te interesa una tarea, comenta allí antes de comenzar para no duplicar trabajo. Al abrir un PR, enlaza la tarea y explica qué cambió, cómo lo probaste y qué quedó sin comprobar.
- Si encontraste un problema, indica tu sistema y navegador, los pasos para reproducirlo y lo que esperabas ver. Usa nombres y datos ficticios.

## Prueba tu cambio

Con Python 3.11 o posterior, ejecuta `python3 server.py` (en Windows, `py -3 server.py`) y abre `http://127.0.0.1:8765` en el mismo equipo. Usa el motor **Demo**.

Antes de abrir el PR:

- Ejecuta `python3 -m unittest -v`. Si cambias JavaScript, ejecuta también `node --check app.js`.
- Si tocas la interfaz, prueba con el teclado y con una ventana estrecha. Comprueba que el chat y los pendientes sigan ahí al recargar.
- Revisa la pestaña [Actions](https://github.com/AndresBarriosProgramacion26/super-dot/actions): la prueba de Chromium abre un servidor local con datos temporales.

Mantén el PR pequeño. Nunca adjuntes claves, cookies, conversaciones reales ni el archivo `superdot-data/state.json`. No expongas el servidor a Internet. Consulta la [licencia MIT](LICENSE) del proyecto.
