"""Super Dot: simulador privado, sin transporte de red ni acceso al servidor."""
import argparse


def valid_id(value):
    return type(value) is int and 0 < value < 2**52


class TelegramDemo:
    def __init__(self, user_id, chat_id, *, enabled=False):
        if not valid_id(user_id) or not valid_id(chat_id):
            raise ValueError("Se requieren dos identificadores numéricos positivos.")
        self.user_id = user_id
        self.chat_id = chat_id
        self.enabled = enabled is True
        self.offset = 0

    def accepts(self, message):
        if not isinstance(message, dict):
            return False
        sender = message.get("from")
        chat = message.get("chat")
        text = message.get("text")
        return (
            isinstance(sender, dict) and sender.get("is_bot") is False
            and valid_id(sender.get("id")) and sender["id"] == self.user_id
            and isinstance(chat, dict) and chat.get("type") == "private"
            and valid_id(chat.get("id")) and chat["id"] == self.chat_id
            and "sender_chat" not in message and "forward_origin" not in message
            and isinstance(text, str) and 0 < len(text) <= 1000
            and bool(text.strip()) and not text.lstrip().startswith("/")
        )

    def poll_once(self, call):
        """Un consumidor secuencial. El transporte simulado devuelve sobres Bot API."""
        if not self.enabled:
            return
        response = call("getUpdates", offset=self.offset, limit=10, allowed_updates=["message"])
        updates = response.get("result") if isinstance(response, dict) else None
        if not isinstance(updates, list) or response.get("ok") is not True or len(updates) > 10:
            raise ValueError("Lote de Telegram inválido.")
        for update in updates:
            uid = update.get("update_id") if isinstance(update, dict) else None
            if type(uid) is not int or not self.offset <= uid < 2**52:
                continue
            self.offset = uid + 1
            message = update.get("message")
            if not self.accepts(message):
                continue
            text = message["text"].strip()
            reply = {
                "hola": "¡Hola! Soy Super Dot. Escribe ayuda para conocer esta demo.",
                "ayuda": "Solo simulo texto privado. No guardo mensajes ni ejecuto acciones.",
            }.get(text.casefold(), f"Demo · Recibí {len(text)} caracteres.")
            result = call("sendMessage", chat_id=self.chat_id, text=reply)
            if not isinstance(result, dict) or result.get("ok") is not True:
                raise ValueError("Falló la respuesta simulada.")


def console(method, **params):
    if method == "getUpdates":
        message = {"from": {"id": 101, "is_bot": False},
                   "chat": {"id": 101, "type": "private"}, "text": input("Tú > ")}
        return {"ok": True, "result": [{"update_id": params["offset"] + 1, "message": message}]}
    if method != "sendMessage":
        raise ValueError("Método desconocido.")
    print("Super Dot >", params["text"])
    return {"ok": True, "result": {}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true", required=True)
    args = parser.parse_args()
    channel = TelegramDemo(101, 101, enabled=args.demo)
    print("Telegram simulado sin red · Solo datos ficticios · Ctrl+C para salir")
    try:
        while True:
            channel.poll_once(console)
    except (EOFError, KeyboardInterrupt):
        print()
