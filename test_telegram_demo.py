import unittest
from unittest.mock import Mock, call

from telegram_demo import TelegramDemo


def update(uid, user=1, chat=2, kind="private", text="hola"):
    return {"update_id": uid, "message": {
        "from": {"id": user, "is_bot": False},
        "chat": {"id": chat, "type": kind}, "text": text}}


class TelegramTests(unittest.TestCase):
    def test_disabled_and_invalid_config(self):
        api = Mock()
        TelegramDemo(1, 2).poll_once(api)
        api.assert_not_called()
        for bad in (True, 0, -1, "1", 1.0, None, 2**52):
            with self.assertRaises(ValueError):
                TelegramDemo(bad, 2)

    def test_private_only(self):
        batch = [update(1, user=9), update(2, chat=9), update(3, kind="group"),
                 update(4, user=True), update(5, chat=2.0), update(6, text="/start"),
                 update(7, text="x"*1001), update(8, text=None), update(9), update(10)]
        batch[-2]["message"]["from"]["is_bot"] = True
        del batch[-1]["message"]["from"]
        api = Mock(return_value={"ok": True, "result": batch})
        channel = TelegramDemo(1, 2, enabled=True)
        channel.poll_once(api)
        self.assertEqual(api.call_count, 1)
        self.assertEqual(channel.offset, 11)

    def test_private_reply_and_replay(self):
        channel = TelegramDemo(1, 2, enabled=True)
        api = Mock(return_value={"ok": True, "result": [update(17), update(17)]})
        channel.poll_once(api)
        channel.poll_once(api)
        self.assertEqual(api.call_args_list, [
            call("getUpdates", offset=0, limit=10, allowed_updates=["message"]),
            call("sendMessage", chat_id=2,
                 text="¡Hola! Soy Super Dot. Escribe ayuda para conocer esta demo."),
            call("getUpdates", offset=18, limit=10, allowed_updates=["message"])])
        self.assertEqual(TelegramDemo(1, 2, enabled=True).offset, 0)

    def test_rejected_batch(self):
        api = Mock(return_value={"ok": False, "result": [update(1)]})
        with self.assertRaises(ValueError):
            TelegramDemo(1, 2, enabled=True).poll_once(api)
        self.assertEqual(api.call_count, 1)
