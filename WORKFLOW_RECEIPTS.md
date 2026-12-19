# Contexto y comprobantes para una tarea de ingeniería

Prototipo offline con datos ficticios. `python3 workflow_receipt_demo.py`
muestra dos vistas separadas: el coordinador recibe identificadores y un
conteo, y solo el ejecutor recibe el identificador de la guía pertinente y
hasta tres resúmenes con fuente y revisión comprobada. La wiki es curada:
no genera resúmenes, no abre archivos, no guarda una base persistente y no
reemplaza la memoria de Super Dot. Falta conectarla a una fuente local.

Para una corrección, el recibo espera que el mismo caso falle en la base y
pase en el cambio, seguido de revisión por un actor distinto y una prueba
funcional. Si cambia el commit, los resultados previos dejan de valer. El
estado solo indica que los recibos declarados cuadran y el cambio puede
pasar a revisión humana: no ejecuta ni autentica pruebas, no publica ni fusiona.

## Procedencia de los patrones

Implementación original. No se instaló ni copió código de los proyectos:

- [LLM Wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f):
  reutilizar resúmenes con referencia a la fuente en lugar de releer todo.
- [Skills for Real Engineers](https://github.com/mattpocock/skills):
  elegir una guía por tipo de trabajo y verificar el mismo caso antes/después.
- [pstack](https://github.com/cursor/plugins/blob/main/pstack/README.md):
  etapas distintas y una validación independiente para el cambio final.
- [gstack](https://github.com/garrytan/gstack): revisión y QA vinculadas
  a evidencias de la versión que se entrega.

Prueba: `python3 -m unittest -v test_workflow_receipt_demo`.
