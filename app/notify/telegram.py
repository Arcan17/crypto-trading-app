"""Notificador por Telegram (opcional).

Usa la API de bots de Telegram via urllib (sin dependencias extra). Necesita un
token de bot y un chat_id, que van en el .env (NUNCA en el codigo).

Como obtenerlos:
  1. Hablar con @BotFather en Telegram -> /newbot -> te da el TOKEN.
  2. Mandarle un mensaje a tu bot, y abrir
     https://api.telegram.org/bot<TOKEN>/getUpdates para ver tu chat_id.

Falla suave: si Telegram no responde, NO tumba el bot. Loggea y sigue. Una
alerta perdida es molesta; un bot caido por una alerta es inaceptable.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request

from app.logs.setup import get_logger
from app.notify.base import Notifier

logger = get_logger("notify.telegram")


class TelegramNotifier(Notifier):
    def __init__(self, bot_token: str, chat_id: str, timeout: float = 5.0) -> None:
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.timeout = timeout

    def send(self, title: str, message: str) -> bool:
        url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
        data = urllib.parse.urlencode(
            {"chat_id": self.chat_id, "text": f"*{title}*\n{message}", "parse_mode": "Markdown"}
        ).encode()
        try:
            req = urllib.request.Request(url, data=data)
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                payload = json.loads(resp.read().decode())
            if not payload.get("ok"):
                logger.warning("Telegram respondio sin ok: %s", payload)
                return False
            return True
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            # Falla suave: avisar en el log pero no romper.
            logger.warning("No se pudo enviar a Telegram: %s", exc)
            return False
