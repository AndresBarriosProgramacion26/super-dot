# Guía web de Super Dot: navegación por secciones

Adaptación propia de [Modern Web Guidance](https://github.com/GoogleChrome/modern-web-guidance)
y de la [guía de navegación de web.dev](https://web.dev/learn/html/navigation).
No instala plugins ni añade dependencias a la aplicación.

- Usa enlaces HTML a encabezados reales para saltar entre conversación,
  pendientes y recordatorios. El foco llega al encabezado y Tab sigue
  por sus controles, incluso sin JavaScript.
- Mantén la estructura y el orden en pantallas estrechas: los enlaces se
  acomodan en filas, con un área táctil de 44 px de alto.
- Conserva el indicador de foco, también con colores forzados. No interceptes
  Tab, Enter ni el historial nativo para desplazarte dentro de la página.

Verificación: `python3 -m unittest -v test_section_navigation`. En el
navegador, verifica los tres saltos con Tab y Enter, y prueba un enlace
directo a `/#reminders-heading` y el diseño en 320–1280 px.
