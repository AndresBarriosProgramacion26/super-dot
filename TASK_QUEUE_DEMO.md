# Cola local de pendientes · Demo

Desde la raíz, con Python 3.11 o posterior y una base dedicada a datos ficticios:

```sh
python3 task_queue_demo.py --db demo.sqlite3 submit ejemplo "Comprar papel"
python3 task_queue_demo.py --db demo.sqlite3 process
python3 task_queue_demo.py --db demo.sqlite3 list
```

`submit` confirma el estado del evento tras el commit. Si se reenvía el mismo
ID con el mismo título literal, responde con el estado guardado. Con otro título
devuelve código 3 sin mostrar la carga. `process` aplica un evento pendiente
por invocación, en orden de recepción. La tarea y el estado `done` del evento
se confirman juntos. `done` indica que se creó la tarea pendiente.

La cola espera entre invocaciones. Para pausarla, deja de invocar `process`.
SQLite conserva los eventos y las tareas en la misma base y serializa
escrituras concurrentes. Mantén el archivo en el disco local. La deduplicación
depende de conservar los eventos. Los datos siguen en el archivo y la demo
carece de rotación o purga automática. La cola funciona fuera de las listas
web y escritorio. La integración con Telegram, los modelos, el autoarranque y
la programación quedan fuera de esta entrega.

`python3 -m unittest -v test_task_queue_demo` usa bases temporales y procesos
reales que salen abruptamente antes o después del commit. La prueba cubre
cierres de proceso y recuperación de SQLite, sin corte físico ni suspensión.

La prueba del ejecutor efímero simula un caso distinto: se crea el pendiente
y se confirma su estado, pero el proceso desaparece antes de responder y
deja su contexto ficticio en una carpeta temporal. Una nueva invocación
reconoce la entrega sin volver a crearla. El supervisor de la prueba limpia
solo la carpeta asignada, y una conexión de solo lectura verifica el recibo.
En ese caso el supervisor sigue vivo; la demo no agrega un ejecutor real.

Otra prueba termina el ejecutor y el supervisor simulado con dos variantes:
antes y después del commit. Un proceso nuevo aplica el evento solo si seguía
pendiente. El arnés exterior conserva la referencia a su carpeta temporal
y es el único que la limpia. La aplicación aún no descubre por sí sola
carpetas abandonadas ni simula un corte eléctrico.
