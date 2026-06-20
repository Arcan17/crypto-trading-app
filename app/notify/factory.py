"""Construccion del notificador segun la config.

Si hay token y chat_id de Telegram en el .env, usa Telegram. Si no, cae a la
consola. Asi la app funciona sin configurar nada, y mejora sola si configuras.
"""

from __future__ import annotations

from app.config import Settings
from app.logs.setup import get_logger
from app.notify.base import Notifier
from app.notify.console import ConsoleNotifier
from app.notify.telegram import TelegramNotifier

logger = get_logger("notify.factory")


def build_notifier(settings: Settings) -> Notifier:
    if settings.telegram_bot_token and settings.telegram_chat_id:
        logger.info("Notificaciones por Telegram activadas.")
        return TelegramNotifier(settings.telegram_bot_token, settings.telegram_chat_id)
    logger.info("Telegram no configurado: notificaciones por consola.")
    return ConsoleNotifier()
