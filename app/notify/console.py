"""Notificador a consola: siempre disponible, sin configuracion.

Es el canal por defecto. Imprime la alerta y la deja en el log. Util en
desarrollo y como respaldo cuando Telegram no esta configurado.
"""

from __future__ import annotations

from app.logs.setup import get_logger
from app.notify.base import Notifier

logger = get_logger("notify.console")


class ConsoleNotifier(Notifier):
    def send(self, title: str, message: str) -> bool:
        logger.info("[ALERTA] %s — %s", title, message)
        print(f"🔔 {title}: {message}")
        return True
