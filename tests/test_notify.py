"""Tests de notificaciones."""

import urllib.error

from app.config import Settings
from app.notify.console import ConsoleNotifier
from app.notify.factory import build_notifier
from app.notify.telegram import TelegramNotifier


def test_console_notifier_envia():
    assert ConsoleNotifier().send("titulo", "mensaje") is True


def test_factory_sin_telegram_usa_consola():
    settings = Settings(_env_file=None)
    assert isinstance(build_notifier(settings), ConsoleNotifier)


def test_factory_con_telegram():
    settings = Settings(_env_file=None, telegram_bot_token="abc", telegram_chat_id="123")
    assert isinstance(build_notifier(settings), TelegramNotifier)


def test_telegram_falla_suave(monkeypatch):
    # Si la red falla, send NO debe lanzar: devuelve False y sigue (sin tocar la red real).
    def _boom(*args, **kwargs):
        raise urllib.error.URLError("sin conexion")

    monkeypatch.setattr("urllib.request.urlopen", _boom)
    notifier = TelegramNotifier("token", "123")
    assert notifier.send("t", "m") is False
