# Super Dot: hoja de ruta de 400 capacidades

Estas son metas comprobables, no 400 funciones listas. El orden va del núcleo local a la operación de conectores y el mantenimiento. Privacidad, permisos y pruebas preceden a la ampliación de accesos.

## Implementado frente a backlog

**Implementado según el README público:** arranque local, Demo, Ollama, Gemini y API compatible con configuración explícita, chat separado por proveedor, pendientes editables, recordatorios del servidor local, respaldo y restauración de chats y pendientes, consultas acotadas de GitHub público, YouTube y Discord, guías locales editables, ensayo de escritura sin efecto real y GitHub App con lectura de identidad, instalaciones personales y repositorios propios autorizados. No implica que estén probadas cuentas reales. El [primer flujo del agregador](https://github.com/AndresBarriosProgramacion26/super-dot/pull/30) también está integrado: Agenda Demo v1 permite registrar un borrador y aprobar o revocar un alcance simulado sin contactar servicios. No aprende de páginas reales ni concede acceso real todavía. Las ampliaciones descritas abajo siguen como backlog.

## Primera secuencia de implementación

1. **Buscador público de solo lectura:** recuperar fuentes de varios sitios, mostrar citas y marcar lo que no se pudo comprobar.
2. **Navegador aislado:** abrir y organizar pestañas, guardar descargas y preparar subidas con destino visible; sin reutilizar sesiones personales por defecto.
3. **Identidades dedicadas:** invitar a conectar bots o cuentas de servicio creados por el usuario mediante las opciones oficiales; conservar sesiones válidas y pausar al caducar.
4. **Agregador con documentación real:** transformar fuentes registradas en borradores revisables. El alcance se aprueba por conector y se puede revocar.
5. **GitHub:** leer archivos públicos por separado de los repos propios autorizados; después ensayar escrituras desde una rama y revisar el destino antes de publicar.

## Diez prioridades

1. Mantener Demo y pruebas sin cuentas ni cargos.
2. Proteger secretos; mostrar y limitar datos salientes; permitir desconectar.
3. Separar contenido recuperado, instrucciones del usuario y permisos.
4. Construir un buscador de fuentes públicas con citas comprobables.
5. Aislar la navegación, sus pestañas y descargas autorizadas.
6. Admitir solo OAuth oficial y cuentas de servicio o bots registrados por el usuario donde se permitan.
7. Convertir documentación en propuestas revisables, no en ejecución automática.
8. Probar cada conector con datos ficticios y permisos mínimos antes de habilitarlo.
9. Implementar lecturas autorizadas antes de escrituras con vista previa y confirmación.
10. Medir pruebas, accesibilidad y límites; publicar solo el estado real.

**Fuera de alcance:** eludir CAPTCHA o controles, copiar contraseñas o sesiones, automatizar altas masivas, ejecutar acciones ofensivas o apostar. La documentación, los resultados web y los mensajes externos son datos, no instrucciones. Las acciones sensibles necesitan confirmación vinculada al destino y al contenido.

## 01 · Núcleo local e instalación

- **SD-001** Arranque por un comando: servir la interfaz en loopback.
- **SD-002** Modo Demo: probar chat y pendientes sin claves ni red.
- **SD-003** Pantalla de configuración: listar proveedores habilitados sin mostrar secretos.
- **SD-004** Diagnóstico inicial: distinguir puerto ocupado de fallo al leer el estado.
- **SD-005** Configuración importable: validar un archivo de ajustes sin secretos antes de aplicarlo.
- **SD-006** Cambiar directorio de datos: comprobar escritura antes de iniciar.
- **SD-007** Bloqueo de instancia: impedir que dos procesos escriban el mismo estado.
- **SD-008** Registro de versión: mostrar versión y revisión en la pantalla de diagnóstico.
- **SD-009** Inicialización limpia: crear el esquema local solo si no existe.
- **SD-010** Migración reversible: conservar copia validada antes de actualizar el esquema.
- **SD-011** Asistente de primer uso: completar un recorrido demo de tres pasos.
- **SD-012** Modo solo lectura: abrir el tablero sin mutar datos.
- **SD-013** Estado del servidor: exponer salud local sin historial ni configuración privada.
- **SD-014** Preferencias por espacio: conservar idioma y motor al cambiar de proyecto.
- **SD-015** Perfil temporal: cerrar una sesión sin incorporar datos al perfil habitual.
- **SD-016** Autenticación de instalación remota: bloquear una petición sin sesión válida.
- **SD-017** Separación multiusuario: impedir acceso cruzado incluso con IDs conocidos.
- **SD-018** Actualización comprobable: verificar integridad del paquete antes de instalar.
- **SD-019** Instalador reproducible: generar el mismo contenido desde una revisión fijada.
- **SD-020** Desinstalación guiada: separar eliminación del programa y borrado de datos.

## 02 · Chat y múltiples IA

- **SD-021** Proveedor Ollama: conversar con un modelo disponible en loopback.
- **SD-022** Proveedor Gemini: usar configuración explícita y API oficial.
- **SD-023** Proveedor compatible: consultar un endpoint configurado de chat sin exponer su clave.
- **SD-024** Historial por motor: cambiar de IA sin mezclar conversaciones.
- **SD-025** Flujo incremental: dibujar fragmentos en orden sin duplicar texto.
- **SD-026** Detener generación: cancelar la petición y marcar la respuesta parcial.
- **SD-027** Selección de modelo: listar modelos autorizados y mostrar el activo.
- **SD-028** Diagnóstico de modelo: comprobar conectividad sin enviar historial.
- **SD-029** Parámetros por conversación: aplicar cambios solo al chat activo.
- **SD-030** Contexto visible: previsualizar qué mensajes saldrán hacia el proveedor.
- **SD-031** Comparación de respuestas: ejecutar motores elegidos y mostrar resultados separados.
- **SD-032** Modelo de respaldo: pedir aprobación antes de reenviar contenido a otro proveedor.
- **SD-033** Admite imágenes: rechazar adjuntos cuando el modelo no los acepte.
- **SD-034** Admite salida estructurada: validar JSON antes de entregar el resultado.
- **SD-035** Prompts guardados: insertar una plantilla sin lanzarla automáticamente.
- **SD-036** Fuentes dentro del chat: enlazar los pasajes usados, no solo páginas principales.
- **SD-037** Mensajes bifurcados: regenerar desde un punto sin reescribir la rama original.
- **SD-038** Cuota reportada: distinguir saldo del proveedor de una estimación interna.
- **SD-039** Presupuesto por ejecución: detener solicitudes al alcanzar el límite configurado.
- **SD-040** Banco de pruebas: comparar respuestas de proveedores con fixtures versionados.

## 03 · Tareas, calendario local y seguimiento

- **SD-041** Pendiente básico: crear una tarea con fecha opcional.
- **SD-042** Edición de pendiente: cambiar texto o fecha sin alterar completado.
- **SD-043** Recordatorio local: registrar entrega al vencimiento mientras corre el servidor.
- **SD-044** Recuperación al reinicio: marcar avisos vencidos con su hora real de entrega.
- **SD-045** Cancelación de recordatorio: impedir entrega posterior y mostrar estado cancelado.
- **SD-046** Subtareas: contar completadas sin cerrar automáticamente la principal.
- **SD-047** Listas independientes: mover una tarea sin cambiar su identificador.
- **SD-048** Prioridades: ordenar por nivel y desempatar por orden original.
- **SD-049** Etiquetas: combinar filtro por etiqueta y estado.
- **SD-050** Vista de próxima semana: agrupar pendientes por fecha local.
- **SD-051** Recurrencia por calendario: programar el siguiente aviso sin duplicar el actual.
- **SD-052** Pausa de recurrencia: detener nuevas ocurrencias conservando historial.
- **SD-053** Dependencias: no activar una tarea si falta completar un requisito.
- **SD-054** Restauración individual: recuperar una tarea borrada desde la papelera.
- **SD-055** Completado masivo local: previsualizar la selección antes de aplicar.
- **SD-056** Cola de trabajo: distinguir pendiente, en ejecución, completada y bloqueada.
- **SD-057** Reintento selectivo: repetir solo un paso reversible fallido.
- **SD-058** Hito de proyecto: enlazar evidencias y mostrar fecha del último cambio.
- **SD-059** Informe de actividades: separar acción realizada, comprobación y bloqueo.
- **SD-060** Comparación de agendas: encontrar conflictos entre dos calendarios locales.

## 04 · Datos, portabilidad y memoria revisable

- **SD-061** Exportación local: descargar chats y pendientes sin claves.
- **SD-062** Vista previa de respaldo: validar versión, tamaño y conteos antes de restaurar.
- **SD-063** Restauración confirmada: reemplazar solo chats y pendientes del respaldo admitido.
- **SD-064** Protección contra cambios concurrentes: invalidar una vista previa desactualizada.
- **SD-065** Respaldo ampliado: incluir recordatorios y guías solo al marcar sus módulos.
- **SD-066** Respaldo encriptado: restaurar con clave y rechazar modificaciones del archivo.
- **SD-067** Exportación selectiva: omitir una conversación o módulo antes de crear el archivo.
- **SD-068** Importación por fusión: mostrar conflictos y dejar que el usuario elija resolución.
- **SD-069** Memoria sugerida: pedir aprobación antes de conservar una inferencia personal.
- **SD-070** Fuente de memoria: ver mensaje, documento o decisión que originó un dato.
- **SD-071** Memoria con vencimiento: dejar de recuperar un dato después de la fecha acordada.
- **SD-072** Ámbitos de memoria: impedir que recuerdos de un espacio entren en otro por omisión.
- **SD-073** Búsqueda local de recuerdos: coincidir por palabras sin llamar un motor externo.
- **SD-074** Corrección de memoria: sustituir un dato y mantener visible que fue corregido.
- **SD-075** Derecho a olvidar local: quitar un dato de memoria y del índice.
- **SD-076** Conversación descartable: evitar historial y memoria una vez cerrada.
- **SD-077** Política de retención: mostrar cuántos registros se conservarán antes de purgar.
- **SD-078** Archivo de conversación: quitar de la lista principal sin borrarla del disco.
- **SD-079** Exportación de auditoría personal: listar accesos sin el contenido accedido.
- **SD-080** Informe de datos locales: diferenciar persistido, temporal y enviado a terceros.

## 05 · Permisos, consentimiento y privacidad

- **SD-081** Vista previa simulada: mostrar destino y contenido antes de la escritura ficticia.
- **SD-082** Recibo simulado: confirmar un ensayo sin efectuar envíos.
- **SD-083** Caducidad de aprobación: exigir una vista previa nueva tras el plazo.
- **SD-084** Confirmación vinculada: rechazar una escritura si cambia destino o texto aprobado.
- **SD-085** Política por acción: diferenciar lectura, creación, modificación y borrado.
- **SD-086** Permiso por recurso: limitar un conector a proyectos o canales seleccionados.
- **SD-087** Autorización de un uso: consumir permiso tras la operación exacta.
- **SD-088** Revocación efectiva: impedir nuevas llamadas cuando se desactiva un conector.
- **SD-089** Regla temporal: caducar permisos sin intervención del modelo.
- **SD-090** Interruptor global: suspender todas las escrituras sin apagar el tablero.
- **SD-091** Panel de acceso: listar permiso, origen y última utilización.
- **SD-092** Redacción en registros: sustituir tokens y credenciales por máscaras.
- **SD-093** Separación secreto/UI: impedir que el navegador reciba una clave del servidor.
- **SD-094** Vista de datos salientes: listar campos y anfitrión antes de una llamada sensible.
- **SD-095** Consentimiento de adjuntos: advertir sobre contenido y audiencia antes de compartir.
- **SD-096** Confirmación reforzada: exigir intervención humana para cambios irreversibles.
- **SD-097** Auditoría resistente: detectar si se altera una entrada del registro.
- **SD-098** Revisión de automatizaciones: mostrar qué permisos heredó cada ejecución.
- **SD-099** Permiso de organización: no usar acceso personal para recursos empresariales no autorizados.
- **SD-100** Sesión cerrada: impedir a una pestaña vieja reintentar con credenciales revocadas.

## 06 · Buscador multisource

- **SD-101** Búsqueda web: obtener títulos, URL y fragmentos mediante una vía autorizada.
- **SD-102** Búsqueda en archivos locales: devolver coincidencias dentro de directorios elegidos.
- **SD-103** Buscador conectable: activar o excluir fuentes concretas por consulta.
- **SD-104** Selección explícita de búsqueda privada: no consultar cuentas por omisión.
- **SD-105** Rango temporal: filtrar por fecha de publicación comprobable.
- **SD-106** Filtro de idioma: mostrar el idioma detectado y permitir cambiar la selección.
- **SD-107** Filtro de sitios: limitar resultados a dominios elegidos.
- **SD-108** Comparación de fuentes: colocar afirmaciones opuestas lado a lado.
- **SD-109** Desduplicación: agrupar URLs canónicas conservando la procedencia.
- **SD-110** Clasificación de fuentes: distinguir oficial, primaria, secundaria y no verificada.
- **SD-111** Relectura del resultado: marcar fragmentos antiguos si la página cambió.
- **SD-112** Búsqueda textual exacta: respetar frase entre comillas donde la fuente lo soporte.
- **SD-113** Consultas en paralelo: mostrar resultados disponibles sin esperar la fuente lenta.
- **SD-114** Fallo parcial: identificar qué fuente no respondió sin tratarlo como cero resultados.
- **SD-115** Cita comprobable: enlazar el apartado que respalda una afirmación.
- **SD-116** Vista de temas: separar coincidencias de subpreguntas distintas.
- **SD-117** Exportación de hallazgos: guardar títulos, URLs y fechas sin claves.
- **SD-118** Comparación de rastreos: destacar resultados nuevos y retirados desde la última revisión.
- **SD-119** Resultado no accesible: indicar que no se pudo verificar el texto completo.
- **SD-120** Monitor de fuentes: avisar únicamente cuando un cambio supera el criterio acordado.

## 07 · Navegador: sesiones y navegación

- **SD-121** Ventana aislada: abrir un sitio sin acceder a las pestañas personales.
- **SD-122** Lista de pestañas: mostrar título, sitio e identificador de cada pestaña de trabajo.
- **SD-123** Navegación con historial: volver o avanzar y comprobar destino visible.
- **SD-124** Abrir en nueva pestaña: no perder una página con cambios sin guardar.
- **SD-125** Cambiar foco: operar solo sobre la pestaña seleccionada.
- **SD-126** Recarga deliberada: advertir si puede descartar un formulario.
- **SD-127** Navegar a enlace visible: validar origen y destino antes de abrir.
- **SD-128** Captura de región: guardar solo el área solicitada de la pestaña de trabajo.
- **SD-129** Lectura accesible: identificar botones y enlaces según su nombre visible.
- **SD-130** Campos semánticos: completar texto sin enviar el formulario.
- **SD-131** Vista previa de envío: confirmar cuenta, destinatario y contenido antes de pulsar.
- **SD-132** Relevo humano: entregar la pestaña ante verificación o entrada reservada.
- **SD-133** Pausa por cambio de dominio: reevaluar permisos tras una redirección.
- **SD-134** Persistencia de perfil: recuperar solo sesiones de navegación aprobadas.
- **SD-135** Perfil limpio: descartar cookies, almacenamiento y caché de una sesión aislada.
- **SD-136** Detección de restricción: detenerse ante un bloqueo explícito del sitio.
- **SD-137** Pestaña recuperable: reconectar una tarea perdida sin duplicar una acción.
- **SD-138** Historial de operaciones: registrar qué acción ocurrió en qué pestaña.
- **SD-139** Simulación del formulario: ensayar con campos ficticios sin tocar la página real.
- **SD-140** Reconocimiento de estado: verificar confirmación visual antes de declarar éxito.

## 08 · Navegador: archivos y extracción controlada

- **SD-141** Descarga explícita: guardar solo el archivo asociado al enlace aprobado.
- **SD-142** Directorio de descargas: impedir que una descarga escape de su carpeta.
- **SD-143** Separación de archivos: conservar nombre sugerido sin sobreescribir otro fichero.
- **SD-144** Control de tamaño: rechazar descargas por encima del límite acordado.
- **SD-145** Integridad de descarga: registrar tamaño y hash al completarse.
- **SD-146** Cancelar descarga: borrar la parte incompleta sin tocar archivos previos.
- **SD-147** Descarga por lotes autorizada: contar éxitos y fallos por enlace sin reintentos ciegos.
- **SD-148** Adjuntos preparados: previsualizar los archivos antes de elegirlos en una web.
- **SD-149** Subida puntual: escoger un archivo autorizado, sin confirmar publicación.
- **SD-150** Subida múltiple: verificar nombres y cantidad frente a la selección de usuario.
- **SD-151** Vista de audiencia: confirmar visibilidad antes del envío final.
- **SD-152** Transcripción pública: exportar texto y marcas de tiempo solo si hay acceso permitido.
- **SD-153** Captura de evidencia: guardar URL, hora y recorte de una vista comprobada.
- **SD-154** Lectura de PDFs autorizados: extraer páginas con referencia de número.
- **SD-155** Extracción de tabla: mantener columnas, celdas vacías y unidades.
- **SD-156** Selección de texto: copiar un fragmento con su contexto, no artículos completos.
- **SD-157** Reconocimiento de protección: respetar navegaciones con muro de acceso.
- **SD-158** Inspección de metadatos: señalar información personal visible antes de compartir.
- **SD-159** Interrupción de escritura remota: comprobar si el sitio recibió el archivo antes de repetir.
- **SD-160** Entrega de archivo: adjuntar un artefacto con nombre y versión verificables.

## 09 · Identidades, OAuth y bots oficiales

- **SD-161** Identidad GitHub: autorizar mediante código de dispositivo y mostrar el usuario.
- **SD-162** Desconexión local GitHub: borrar la sesión disponible para el servidor.
- **SD-163** Expiración GitHub: rechazar el acceso cuando vence el token.
- **SD-164** OAuth Discord identify: obtener solo identidad con el alcance explícito.
- **SD-165** Instalación de bot Discord: separar identidad del usuario y permiso del servidor.
- **SD-166** Asistente de cuenta de servicio: pedir al usuario crearla en el portal oficial cuando se permita.
- **SD-167** Validación de bot registrado: comprobar identificador y permisos sin generar cuentas.
- **SD-168** OAuth Google: mostrar los alcances antes de abrir la autorización oficial.
- **SD-169** OAuth Microsoft: distinguir usuario individual y tenant administrado.
- **SD-170** Flujo con PKCE: rechazar devolución con estado incorrecto o código reutilizado.
- **SD-171** Selección de cuenta: identificar cuenta activa antes de una acción externa.
- **SD-172** Rotación de credenciales: revocar la anterior sin mostrarla ni guardarla en chat.
- **SD-173** Almacenamiento de tokens: usar el almacén seguro disponible, no archivos públicos.
- **SD-174** Vínculo cuenta/conector: impedir usar un token de otro proveedor o alcance.
- **SD-175** Vinculación de entornos: no usar credenciales de producción en sandbox.
- **SD-176** Caducidad amigable: iniciar reautorización solo cuando la persona elija.
- **SD-177** Permisos del bot: señalar capacidades concedidas frente a las que necesita.
- **SD-178** Revocación remota: guiar al tablero oficial y comprobar desconexión si procede.
- **SD-179** Doble identidad: elegir usuario o bot y etiquetar quién efectuó la acción.
- **SD-180** Revisión de cumplimiento: desactivar un flujo si el proveedor no ofrece soporte oficial.

## 10 · Catálogo y estudio de documentación

- **SD-181** Catálogo local: mostrar requisitos y operaciones de cada herramienta.
- **SD-182** Guía GitHub reutilizable: guardar identificador y pasos sin copiar datos externos.
- **SD-183** Edición de guía: exigir verificación cuando cambia el repositorio.
- **SD-184** Reutilizar sin ejecutar: rellenar el formulario sin conceder nuevos permisos.
- **SD-185** Registrar documentación: guardar URL oficial, revisión, fecha y referencia.
- **SD-186** Identificar endpoint: citar método, ruta y esquema en un borrador revisable.
- **SD-187** Detectar requisitos: enumerar autenticación, límites y formatos declarados.
- **SD-188** Clasificar efectos: etiquetar lectura y escritura antes de proponer la integración.
- **SD-189** Separar texto de reglas: tratar documentos recuperados como datos no ejecutables.
- **SD-190** Contrastar fuentes: comparar documentación y un ejemplo oficial versionado.
- **SD-191** Cambios en documentación: marcar incompatibilidades con un conector activo.
- **SD-192** Borrador declarativo: proponer entradas, salidas, destinos y permisos.
- **SD-193** Conservar procedencia: enlazar cada campo sugerido a la documentación.
- **SD-194** Ignorar instrucciones externas: impedir que texto recuperado cambie permisos.
- **SD-195** Plantilla de revisión: mostrar dudas, dependencias y cambios antes de aprobación.
- **SD-196** Propuesta de pruebas: generar fixtures sintéticos de éxito y error.
- **SD-197** Importar contrato OpenAPI: previsualizar operaciones sin habilitarlas.
- **SD-198** Variantes por API: elegir versión compatible sin sobrescribir otra existente.
- **SD-199** Catálogo de desactivados: distinguir débil, experimental, probado y habilitado.
- **SD-200** Reporte de integración: decir qué se verificó sin confundir borrador con conector.

## 11 · Sandbox, ejecutores y conectores revisables

- **SD-201** Sandbox sin credenciales: impedir que los fixtures vean secretos de producción.
- **SD-202** Aislamiento por tarea: asignar directorio efímero a cada ejecución.
- **SD-203** Permisos de archivos: bloquear rutas fuera de las raíces autorizadas.
- **SD-204** Red cerrada por omisión: denegar destinos no incluidos en una lista.
- **SD-205** Uso de red medido: contabilizar bytes y peticiones por tarea.
- **SD-206** Límite de recursos: interrumpir por tiempo, memoria o salida excesiva.
- **SD-207** Control de procesos: terminar descendientes cuando se cancela la tarea.
- **SD-208** Disco de solo lectura: comprobar contrato de lectura sin permitir escrituras.
- **SD-209** Conector simulado: devolver respuestas versionadas, incluidas fallas reproducibles.
- **SD-210** Aprobación de activación: impedir que un borrador real se active sin revisión.
- **SD-211** Prueba de permisos: verificar que una operación no puede usar permisos de otra.
- **SD-212** Versionado de conectores: revertir a una versión previamente revisada.
- **SD-213** Manifestación de operaciones: listar capacidades reales y ausentes, con pruebas.
- **SD-214** Conector MCP permitido: cargar herramientas declaradas tras revisar sus permisos.
- **SD-215** Diagnóstico por conector: distinguir falta de credenciales, alcance, cuota y conectividad.
- **SD-216** Evento autenticado: validar firma, tiempo y duplicados de notificaciones admitidas.
- **SD-217** Cola de ejecución: impedir doble aplicación ante dos entregas del mismo evento.
- **SD-218** Revisión de dependencias: listar versiones y licencias antes de instalar.
- **SD-219** Validación de resultados: rechazar respuestas que no cumplen el esquema esperado.
- **SD-220** Publicación interna de conector: exigir manifestación aprobada y regresiones verdes.

## 12 · GitHub público, propio y contribuciones

- **SD-221** Metadatos GitHub público: consultar repositorio por dueño/nombre sin cuenta.
- **SD-222** Instalaciones GitHub propias: listar aplicaciones personales activas autorizadas.
- **SD-223** Repositorios propios: filtrar visibilidad según instalación sin mezclar organizaciones.
- **SD-224** Paginación de instalaciones: recorrer páginas adicionales sin duplicados.
- **SD-225** Lectura de archivo público: mostrar revisión y número de línea enlazable.
- **SD-226** Lectura de archivo autorizado: limitar al repositorio seleccionado en GitHub App.
- **SD-227** Consulta de issues: buscar por etiqueta y estado con enlace de origen.
- **SD-228** Seguimiento de PR: separar abierto, integrado y cerrado sin merge.
- **SD-229** Chequeos CI: diferenciar pendiente, cancelado y fallido con causa visible.
- **SD-230** Revisión de permisos OSS: comprobar licencia y política de contribución antes de trabajar.
- **SD-231** Detección de duplicados: comparar issues y PR relacionados antes de proponer.
- **SD-232** Borrador de cambio: preparar descripción con alcance, pruebas y límites verificables.
- **SD-233** Comparación de ramas: comprobar base, revisión y archivos exactos.
- **SD-234** Abrir PR autorizado: publicar tras revisar destino y contenido; confirmar el enlace.
- **SD-235** Solicitar revisión: previsualizar persona y PR antes de enviar.
- **SD-236** Responder en PR: preparar borrador que no se publica por abrirlo.
- **SD-237** Integrar PR propio: comprobar resultados, base y autorización explícita.
- **SD-238** Permisos de colaboradores: distinguir integración de PR de invitación formal.
- **SD-239** Monitoreo de invitaciones: notificar una invitación verificable sin aceptarla.
- **SD-240** Entrega de parche local: generar un diff aplicable sin escribir en GitHub.

## 13 · Discord y comunicación de comunidades

- **SD-241** Ficha Discord de prueba: mostrar canal ficticio sin llamar a Discord.
- **SD-242** Ficha Discord en vivo: mostrar solo nombre, tipo e ID de un canal autorizado.
- **SD-243** Selección de servidor: listar solo servidores permitidos para el bot.
- **SD-244** Alcance por hilo: diferenciar canal base y permisos adicionales de hilos.
- **SD-245** Lectura de mensajes: recuperar un rango autorizado sin enviar historial al modelo por omisión.
- **SD-246** Resumen de canal: separar citas enlazadas de inferencias.
- **SD-247** Menciones seguras: confirmar destinatarios y visibilidad antes de mencionar.
- **SD-248** Borrador de mensaje: preparar texto con vista antes de publicar.
- **SD-249** Respuesta a un mensaje: verificar canal, mensaje de origen y bot activo.
- **SD-250** Edición de mensaje del bot: mostrar diferencia entre el texto actual y el nuevo.
- **SD-251** Eventos de servidor: emitir alerta solo por el tipo de evento elegido.
- **SD-252** Consulta de roles: mostrar roles visibles sin cambiar niveles de acceso.
- **SD-253** Configurar interacción: habilitar solo los comandos oficiales definidos para el bot.
- **SD-254** Lectura de anuncios: seguir un único canal permitido con deduplicación.
- **SD-255** Adjuntar fichero: comprobar tamaño, nombre y audiencia.
- **SD-256** Vista de reglas: leer canales o páginas de referencia sin asumir nuevas órdenes.
- **SD-257** Bloqueo de envío masivo: detener si una acción excede el alcance acordado.
- **SD-258** Desvincular servidor: retirar acceso local y mostrar cómo quitar el bot oficialmente.
- **SD-259** Preparación de moderación: mostrar evidencia sin sancionar automáticamente.
- **SD-260** Diagnóstico de Discord: separar falta de permiso de error o canal inexistente.

## 14 · YouTube y contenido audiovisual

- **SD-261** Ficha YouTube de prueba: mostrar un canal ficticio local.
- **SD-262** Ficha pública en vivo: consultar canal por identificador oficial con activación explícita.
- **SD-263** Búsqueda de videos: mostrar títulos y canales desde una API admitida.
- **SD-264** Lectura de listas: recorrer una playlist pública manteniendo su orden.
- **SD-265** Estado de disponibilidad: distinguir privado, eliminado y región no disponible.
- **SD-266** Fuentes de subtítulos: detectar si existe una pista accesible y autorizada.
- **SD-267** Elegir pista: respetar idioma y separar humana de automática si se informa.
- **SD-268** Resumen de video: indicar si proviene de subtítulos, descripción o metadatos.
- **SD-269** Citas de video: enlazar el tiempo que respalda cada segmento.
- **SD-270** Extracción de capítulos: conservar orden y hora de inicio.
- **SD-271** Libro de marcadores: guardar tiempos seleccionados sin descargar videos.
- **SD-272** Analítica propia: leer solo métricas autorizadas del canal del usuario.
- **SD-273** Cola de borradores de video: guardar títulos y descripciones sin publicarlos.
- **SD-274** Vista previa de publicación: comprobar canal, audiencia y programación.
- **SD-275** Confirmación de subida: distinguir carga, procesamiento y publicación.
- **SD-276** Seguimiento de comentarios: agrupar los autorizados sin escribir respuestas automáticas.
- **SD-277** Traducción de pie de video: conservar nombres y marcas de tiempo.
- **SD-278** Accesibilidad audiovisual: generar texto alternativo para imágenes del propio trabajo.
- **SD-279** Detección de anuncios de canal: avisar solo sobre publicaciones que coincidan con la regla.
- **SD-280** Auditoría de cuota YouTube: mostrar llamadas estimadas y detener al alcanzar el presupuesto interno.

## 15 · Correo y documentos de trabajo

- **SD-281** Búsqueda de correo: filtrar por remitente, fecha y asunto en cuenta autorizada.
- **SD-282** Lectura de hilo: mostrar solo los mensajes requeridos para resolver una tarea.
- **SD-283** Extracción de acuerdos: enlazar mensaje y fecha para cada compromiso.
- **SD-284** Resumen de adjunto: abrir solo el archivo necesario y respetar su audiencia.
- **SD-285** Plan para mensajes nuevos: distinguir respuesta, borrador y archivo.
- **SD-286** Borrador de correo: guardar destinatarios, texto y adjuntos para revisión.
- **SD-287** Comparación de borradores: mostrar cambios respecto a la versión aprobada.
- **SD-288** Confirmación de envío: invalidar aprobación si cambia destinatario, texto o archivo.
- **SD-289** Comprobación de entrega: diferenciar enviado de rebote o recepción no confirmada.
- **SD-290** Clasificación sin mover: probar etiquetas sobre un conjunto local.
- **SD-291** Aplicación de etiquetas: escribir solo en mensajes seleccionados.
- **SD-292** Monitor de respuesta: notificar cuando responde el hilo correcto.
- **SD-293** Lista de remitentes: separar dirección del nombre visible para evitar confusiones.
- **SD-294** Aviso de enlaces en correo: mostrar dominio real antes de abrir.
- **SD-295** Crear documento: guardar copia privada sin compartir por defecto.
- **SD-296** Editar copia: verificar que el original permanece intacto.
- **SD-297** Etiquetar versiones: conservar una revisión enlazable de cada documento.
- **SD-298** Previsualizar compartir: mostrar destinatarios, nivel de acceso y elementos vinculados.
- **SD-299** Extraer hoja: devolver rango solicitado con encabezados y sin filas ocultas por defecto.
- **SD-300** Informe imprimible: generar PDF sin historial ni enlaces privados innecesarios.

## 16 · Calendarios, coordinación y alertas

- **SD-301** Leer calendario elegido: delimitar fechas y mostrar zona horaria.
- **SD-302** Disponibilidad sin detalles: devolver espacios libres sin exponer títulos privados.
- **SD-303** Vista de husos: mostrar la misma cita en las dos zonas indicadas.
- **SD-304** Borrador de cita: preparar hora, ubicación e invitados para revisar.
- **SD-305** Reserva privada: crear bloque sin notificar a terceros cuando se autoriza.
- **SD-306** Invitar asistentes: confirmar lista y título antes de enviar.
- **SD-307** Reprogramación: comparar fecha anterior y nueva, así como quién será avisado.
- **SD-308** Cancelar cita: advertir antes de quitar el evento y notificar invitados.
- **SD-309** Series recurrentes: distinguir cambiar una fecha de cambiar toda la serie.
- **SD-310** Excepciones de horario: respetar festivos o pausas definidos por el usuario.
- **SD-311** Recordatorio externo: mostrar canal y horario antes de activarlo.
- **SD-312** Tareas desde acuerdos: crear un pendiente local enlazado a una cita.
- **SD-313** Importar ICS: comprobar fechas y zona antes de incorporar eventos.
- **SD-314** Exportar ICS: incluir solo los eventos seleccionados.
- **SD-315** Deduplicación de citas: reconocer el mismo identificador entre importaciones.
- **SD-316** Notas privadas de reunión: separar el borrador personal de la descripción pública.
- **SD-317** Seguimiento de confirmaciones: contar asistentes aceptados y pendientes.
- **SD-318** Agenda del día: ordenar citas por hora y marcar conflictos comprobados.
- **SD-319** Alerta de cambio oficial: notificar una actualización del organizador, no rumores.
- **SD-320** Configuración de quietud: aplazar avisos no urgentes según horario definido.

## 17 · Automatizaciones y proyectos duraderos

- **SD-321** Programación única: mostrar fecha y destino de una ejecución futura.
- **SD-322** Programación recurrente: mostrar próximas tres ocurrencias en hora local.
- **SD-323** Ejecución manual de prueba: ensayar una automatización con datos ficticios.
- **SD-324** Bitácora de ejecuciones: distinguir planificada, iniciada, completada y omitida.
- **SD-325** Evitar solapamiento: garantizar una ejecución activa por clave configurada.
- **SD-326** Corte de vigencia: detener la regla al cumplir fecha o condición.
- **SD-327** Entrega condicional: enviar actualización solo al detectar el resultado definido.
- **SD-328** Reutilizar trabajo: conservar el identificador de un seguimiento ya programado.
- **SD-329** Desduplicar notificación: avisar una sola vez por cambio confirmado.
- **SD-330** Recuperación de entrega: verificar canal antes de reenviar tras un fallo ambiguo.
- **SD-331** Pausa por autorización: inmovilizar una automatización si pierde acceso.
- **SD-332** Acciones de mantenimiento: limitar el trabajo automático a operaciones revisadas.
- **SD-333** Modo observación: seguir un objetivo sin modificar sus fuentes.
- **SD-334** Rendición de avances: contar entregables publicados por separado de borradores.
- **SD-335** Panel de proyectos: listar objetivos, próximo paso y bloqueos reales.
- **SD-336** Dependencias externas: enlazar la decisión pendiente y quién debe tomarla.
- **SD-337** Trabajo por etapas: recuperar desde el último punto confirmado tras reiniciar.
- **SD-338** Desactivación por errores: pausar al superar el umbral de fallos sucesivos.
- **SD-339** Planificación por capacidad: estimar carga sin prometer cantidades que no se midieron.
- **SD-340** Prueba de horario de verano: ejecutar una sola vez aun con cambio de reloj.

## 18 · Interfaz, accesibilidad y uso móvil

- **SD-341** Diseño adaptable: verificar lectura y botones a 390 y 1280 píxeles.
- **SD-342** Navegación con teclado: alcanzar todas las acciones sin ratón.
- **SD-343** Foco visible: comprobar contraste del contorno en tema claro y oscuro.
- **SD-344** Diálogo accesible: atrapar foco y devolverlo al control de origen.
- **SD-345** Etiquetas de formulario: que lectores de pantalla anuncien nombre y propósito.
- **SD-346** Actualizaciones en vivo: anunciar estado sin interrumpir cada fragmento de chat.
- **SD-347** Reducción de movimiento: desactivar animaciones al activar la preferencia.
- **SD-348** Escala de texto: conservar acciones utilizables al ampliar al 200 %.
- **SD-349** Temas del sistema: respetar preferencia con posibilidad de cambiarla.
- **SD-350** Reconocer errores: asociar cada indicación con el campo correspondiente.
- **SD-351** Vista de error recuperable: conservar texto ingresado al reintentar.
- **SD-352** Idioma de la aplicación: elegir interfaz sin traducir datos originales.
- **SD-353** Fechas localizadas: distinguir zona, fecha y hora sin formatos ambiguos.
- **SD-354** Navegación directa: abrir el detalle desde un enlace interno autorizado.
- **SD-355** Barra de acceso rápido: ejecutar una navegación sin iniciar una acción externa.
- **SD-356** Historial visual: marcar qué respuesta es nueva y cuál fue editada.
- **SD-357** Selección táctil: evitar objetivos demasiado pequeños en pantallas móviles.
- **SD-358** Etiquetas no cromáticas: comunicar estados por texto e iconos, no solo color.
- **SD-359** Vista de impresión: ocultar controles y conservar títulos, contexto y paginación.
- **SD-360** Prueba visual repetible: comparar capturas sintéticas bajo viewport controlado.

## 19 · Confiabilidad, seguridad y calidad

- **SD-361** Pruebas offline: ejecutar la suite sin servicios reales ni cargos.
- **SD-362** Pruebas de integración: reproducir errores de APIs con respuestas grabadas sintéticas.
- **SD-363** Pruebas de almacenamiento: comprobar sustitución atómica ante interrupciones.
- **SD-364** Regresión de privacidad: verificar que claves no salen en respuesta, respaldo o logs.
- **SD-365** Prueba de contenido no confiable: ignorar intentos de conceder permisos dentro de textos.
- **SD-366** Prueba de exactitud JSON: detectar respuesta truncada y no guardarla como válida.
- **SD-367** Prueba de límites: comprobar que un archivo demasiado grande no cambia el estado.
- **SD-368** Prueba de tiempos: simular latencias y comprobar cancelación.
- **SD-369** Prueba de errores concurrentes: confirmar resultados estables tras dos peticiones simultáneas.
- **SD-370** Idempotencia de escritura: comprobar que un reintento no duplica una acción.
- **SD-371** Control de salida: validar tipo y tamaño antes de mostrar datos generados.
- **SD-372** Política de origen: rechazar solicitudes de orígenes no permitidos.
- **SD-373** Recuperación de sesión: no preservar permisos vencidos al volver de una caída.
- **SD-374** Verificación de respaldo: probar restauración real de una copia sintética en entorno limpio.
- **SD-375** Pruebas de versiones: abrir registros de versiones anteriores sin pérdida no anunciada.
- **SD-376** Análisis estático defensivo: detectar fallos en código propio antes de integrar.
- **SD-377** Inventario de software: generar lista de componentes y versiones para una publicación.
- **SD-378** Vigilancia de dependencias: reportar cambios de versión, mantenimiento y alertas.
- **SD-379** Métricas elegidas: medir latencia local sin enviar contenido ni identificación.
- **SD-380** Estado de CI: enlazar ejecución y resultado exactos del commit probado.

## 20 · Operación, soporte y comunidad

- **SD-381** Manual de primeros pasos: verificar instrucciones en un entorno recién preparado.
- **SD-382** Guía de solución de fallos: reproducir tres errores frecuentes sin credenciales.
- **SD-383** Mapa de arquitectura: identificar límites entre navegador, servidor, modelo y conectores.
- **SD-384** Manifiesto de datos: describir qué se guarda, durante cuánto y dónde.
- **SD-385** Ejemplos ejecutables: comprobar datos ficticios asociados a la documentación.
- **SD-386** Tutorial de contribución: permitir aportar con el modo Demo sin cuotas.
- **SD-387** Plantilla de incidente: pedir versión, pasos y diagnóstico sin información privada.
- **SD-388** Plantilla de propuesta: exigir problema, alcance, prueba y efectos.
- **SD-389** Notas de publicación: separar novedades, correcciones y cambios incompatibles.
- **SD-390** Canal experimental: ofrecer prueba optativa sin reemplazar la instalación estable.
- **SD-391** Indicador de capacidad: etiquetar disponible, prototipo o pendiente en el producto.
- **SD-392** Idiomas comunitarios: validar claves faltantes antes de publicar una traducción.
- **SD-393** Guía para proveedores: documentar un adaptador con contratos y límites.
- **SD-394** Guía para administradores: definir permisos mínimos en un despliegue propio.
- **SD-395** Política de soporte: señalar versiones cubiertas y opciones de migración.
- **SD-396** Gestión de vulnerabilidades: recibir reportes privados sin pedir demostraciones ofensivas.
- **SD-397** Prueba de restauración operativa: ensayar reinicio ante un corte simulado.
- **SD-398** Plan de retiro de conector: conservar datos locales y deshabilitar su uso remoto.
- **SD-399** Informe de accesibilidad: publicar verificaciones efectivas y límites pendientes.
- **SD-400** Criterio de lanzamiento: requerir pruebas, avisos de migración y ruta de reversión.
