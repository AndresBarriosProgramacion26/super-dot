# Vista previa del contexto de una microtarea

Desde la raíz, ejecuta `python3 context_demo.py revisar` o
`python3 context_demo.py redactar`. Cada invocación imprime un paquete JSON
con un UUID nuevo, el espacio, la microtarea y el rol del fixture elegido.
El identificador distingue intentos y carece de función de autenticación.

El catálogo local determina las guías solicitadas y las permitidas para ese
rol. El paquete revela únicamente IDs de guías con aprobación explícita en ese
espacio y encabezados y resúmenes de notas aprobadas del mismo espacio. El
orden sigue la configuración. Si hay aprobaciones contradictorias para el
mismo ID y espacio, ese recuerdo o guía se omite en cualquier orden.
Las exclusiones se informan por motivo y
cantidad, sin mostrar el contenido descartado. El tamaño máximo es de 4096
bytes, con hasta cuatro guías y cuatro notas. Los fixtures son la única fuente
de datos. La demo opera en memoria y carece de almacenamiento de sesiones,
historial, agentes, modelos, ejecución de guías y conexiones externas.

La separación entre referencias y contenido toma como inspiración
[la memoria por capas de Engram](https://github.com/Gentleman-Programming/engram/blob/main/docs/codebase/memory-core.md).
La selección de una guía para una tarea concreta se inspira en
[verification-loop de ECC](https://github.com/affaan-m/ECC/blob/main/skills/verification-loop/SKILL.md).
La implementación es original.

Pruebas locales: `python3 -m unittest -v test_context_demo`.
