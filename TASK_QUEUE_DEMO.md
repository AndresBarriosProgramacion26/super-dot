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
