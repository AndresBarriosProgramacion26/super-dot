# Telegram simulado

Ejecuta `python3 telegram_demo.py --demo` y escribe **hola** o **ayuda**.
Usa datos ficticios. Otros textos reciben un conteo. Ctrl+C termina la sesión.
La consola representa al usuario y chat privados ficticios 101. El dueño fija
ambos identificadores al construir TelegramDemo, nunca desde un mensaje.
El adaptador está apagado por defecto y separado del servidor. No abre puertos,
lee conversaciones, llama modelos ni guarda mensajes. No hay bot conectado.

Implementación propia basada en la política de remitentes permitidos de
[OpenClaw](https://docs.openclaw.ai/channels/telegram) y los contratos
[getUpdates](https://core.telegram.org/bots/api#getupdates) y
[sendMessage](https://core.telegram.org/bots/api#sendmessage) de Telegram.
Solo se inyecta un simulador. Un consumidor procesa lotes ordenados de hasta
10 eventos y texto de hasta 1000 caracteres. El cursor en RAM avanza incluso
para descartes y antes del envío. Un fallo puede perder la respuesta y
reiniciar borra la deduplicación.

Para un bot real faltan consentimiento y configuración local segura del token,
transporte HTTPS limitado, control de frecuencia, tratamiento de errores,
cursor durable y recuperación ante cambios de secuencia tras inactividad.
