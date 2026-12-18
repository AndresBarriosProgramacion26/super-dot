# Vista previa del plan de microtareas

La demo ordena un plan antes de entregarlo a un orquestador. Verifica que
cada ID sea único, que sus dependencias existan y que no haya ciclos;
si falla una sola comprobación, no devuelve etapas parciales.

Desde la raíz del proyecto:

```sh
python3 plan_demo.py --demo
```

Para una prueba personalizada, la terminal puede recibir JSON por entrada
estándar con una única clave `tasks`. Cada entrada tiene solo `id` y una
lista `needs` de IDs:

```json
{"tasks":[{"id":"pruebas","needs":["preparar"]},{"id":"preparar","needs":[]}]}
```

La salida muestra etapas; las tareas de una misma etapa no dependen entre
sí. Esto no significa que el programa las ejecute en paralelo: no encola,
ejecuta, guarda ni otorga permisos a ninguna tarea. El límite es 16 KiB
de JSON UTF-8, 32 tareas y ocho dependencias por tarea. Las etapas dentro
de una misma fase se ordenan por ID. La guía de
[graphlib](https://docs.python.org/3/library/graphlib.html) explica el
orden topológico de dependencias.

Pruebas: `python3 -m unittest -v test_plan_demo`.
