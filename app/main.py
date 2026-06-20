"""Entrypoint de la app — Fase 1.

Por ahora solo: carga config validada, configura logging, imprime un resumen
seguro (sin secretos) y registra un evento de arranque en la auditoria.

Es deliberadamente aburrido: en Fase 1 el objetivo es probar que los cimientos
(config, logging, auditoria) funcionan antes de agregar logica de trading.

Uso:
    python -m app.main
"""

from __future__ import annotations

from app.config import get_settings
from app.logs.decision_logger import DecisionLogger
from app.logs.setup import setup_logging


def main() -> None:
    settings = get_settings()
    logger = setup_logging(settings)

    logger.info("=== crypto-trading-app — arranque (Fase 1) ===")
    logger.info("Modo de operacion: %s", settings.trading_mode.value.upper())
    logger.info(
        "Mercado: %s @ %s en %s", settings.base_symbol, settings.timeframe, settings.exchange_id
    )

    if settings.is_paper:
        logger.info(
            "PAPER TRADING: capital simulado %.2f USDT, riesgo %.1f%% por trade.",
            settings.paper_starting_balance,
            settings.risk_per_trade * 100,
        )

    # Resumen de config con secretos ocultos — apto para auditar
    logger.debug("Config activa: %s", settings.redacted())

    # Primer registro en la auditoria interna
    audit = DecisionLogger()
    audit.log_event(
        "startup",
        "App iniciada en modo paper",
        mode=settings.trading_mode.value,
        symbol=settings.base_symbol,
        timeframe=settings.timeframe,
    )
    logger.info("Evento de arranque registrado en la auditoria. Cimientos OK.")


if __name__ == "__main__":
    main()
