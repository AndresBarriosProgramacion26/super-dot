# Referencias de código con Graphify (prototipo local)

Engram y las guías aprobadas siguen preparando la memoria y las skills de la
microtarea. Esta prueba solo orienta al revisor: le entrega archivos y números
de línea autorizados antes de que abra código. El orquestador conserva sus
estados y resúmenes; no carga el grafo ni estas referencias. La Agenda, las
reservas y los proveedores no cambian.

## Entrada local optativa

El anfitrión elige un `graph.json` que generó él mismo a partir del código
permitido, verifica el commit de un checkout limpio y establece la lista exacta
de archivos que el agente puede consultar y qué archivo es el foco. El lector
funciona con la [exportación estructural de Graphify](https://github.com/Graphify-Labs/graphify/blob/05849b4d4fca94a4cba8b70501346720246106ed/graphify/export.py)
probada en la revisión indicada: esquema `1`, `nodes`, `links` y
`built_at_commit`. El campo de commit detecta desfases; no autentica un
grafo ni concede acceso. Usa un artefacto fiable generado para ese ámbito, no
uno recibido de un sitio, otro espacio o un agente. Super Dot no ejecuta
Graphify, no instala sus hooks y no activa la extracción semántica ni la nube.

```sh
python3 graph_context_demo.py revisar \
  --graph /ruta/local/graph.json \
  --revision COMMIT_DE_40_CARACTERES \
  --allow-file test_context_demo.py \
  --allow-file context_demo.py \
  --focus-file test_context_demo.py
```

El prototipo entrega hasta ocho referencias, con un máximo propio de 768 bytes
y el tope total de 4.096 bytes del paquete de contexto. Nunca copia código,
etiquetas o texto del grafo. Prioriza el foco y considera conexiones explícitas
(`EXTRACTED`) de un paso sin atravesar archivos no autorizados. Un grafo
ausente, incompatible o de otro commit no habilita una lectura amplia
automática. Si la tarea necesita más, el revisor abre solamente el tramo
autorizado y verifica el hallazgo contra el código.

## Qué medimos

En Linux, Graphify generó localmente un grafo real de dos archivos de Super Dot
(28 nodos y 68 enlaces). Con `o200k_base`, los dos archivos completos
sumaron 2.583 tokens y las ocho referencias sumaron 84; el paquete de contexto
completo fue de 172. Es una medición de orientación inicial, no de todo el
trabajo: el revisor aún puede tener que leer código y otros modelos tokenizan
distinto. No medimos calidad de respuestas, costes reales, Windows ni repos
grandes. Falta medir lecturas adicionales y aciertos antes de afirmar ahorro
neto. No se usó una API de modelos ni la nube de Graphify.

```sh
python3 -m unittest -v test_graph_context_demo
```
