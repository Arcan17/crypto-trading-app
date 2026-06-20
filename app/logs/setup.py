"""Configuracion central de logging.

Logueamos a consola (para ver en vivo) y a archivo (para auditar despues).
En trading, los logs no son un lujo: son la caja negra. Si algo sale mal,
el log es la unica forma de reconstruir QUE paso y POR QUE.
"""

from __future__ import annotations

import logging

from app.config import PROJECT_ROOT, Settings

_CONFIGURED = False


def setup_logging(settings: Settings, quiet_console: bool = False) -> logging.Logger:
    """Configura el logger raiz de la app a partir de la config.

    Idempotente: si ya se configuro, no duplica handlers.

    quiet_console=True sube el nivel de la consola a WARNING: los logs INFO van
    solo al archivo. Util en los CLI, donde la salida 'print' del usuario no debe
    mezclarse con el ruido de logging.
    """
    global _CONFIGURED

    logger = logging.getLogger("app")
    if _CONFIGURED:
        return logger

    logger.setLevel(settings.log_level)

    fmt = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Handler de consola (silenciable para que los CLI tengan salida limpia)
    console = logging.StreamHandler()
    console.setFormatter(fmt)
    console.setLevel(logging.WARNING if quiet_console else settings.log_level)
    logger.addHandler(console)

    # Handler de archivo
    log_path = (PROJECT_ROOT / settings.log_file).resolve()
    log_path.parent.mkdir(parents=True, exist_ok=True)
    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    file_handler.setFormatter(fmt)
    logger.addHandler(file_handler)

    logger.propagate = False
    _CONFIGURED = True
    logger.debug("Logging configurado. Archivo: %s", log_path)
    return logger


def get_logger(name: str) -> logging.Logger:
    """Devuelve un logger hijo del logger 'app' (ej. get_logger('data'))."""
    return logging.getLogger(f"app.{name}")
