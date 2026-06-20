"""Adaptador de Binance usando CCXT — SOLO datos publicos.

No usa API keys: pedimos OHLCV y tickers, que son publicos. Nada de operar.

Dos defensas importantes contra el mundo real:
  1. Rate limiting: Binance te banea temporalmente si pedís demasiado rapido.
     CCXT lo maneja con enableRateLimit=True (espera sola entre requests).
  2. Reintentos con backoff: las redes fallan. Si una request falla por red,
     reintentamos esperando cada vez mas (1s, 2s, 4s...) en vez de rendirnos
     o martillar el servidor.
"""

from __future__ import annotations

import time

import ccxt

from app.exchanges.base import MarketDataSource
from app.logs.setup import get_logger
from app.models.candle import Candle
from app.models.ticker import Ticker

logger = get_logger("exchange.binance")


class BinanceExchange(MarketDataSource):
    """Fuente de datos publica de Binance (spot)."""

    def __init__(self, max_retries: int = 3, backoff_base: float = 1.0) -> None:
        # enableRateLimit hace que CCXT respete los limites de Binance solo.
        self._client = ccxt.binance({"enableRateLimit": True})
        self.max_retries = max_retries
        self.backoff_base = backoff_base

    @property
    def name(self) -> str:
        return "binance"

    def fetch_ohlcv(
        self,
        symbol: str,
        timeframe: str,
        limit: int = 500,
        since: int | None = None,
    ) -> list[Candle]:
        raw = self._with_retries(
            lambda: self._client.fetch_ohlcv(symbol, timeframe, since=since, limit=limit),
            descripcion=f"fetch_ohlcv {symbol} {timeframe}",
        )
        candles = [Candle.from_ccxt(row) for row in raw]
        logger.info("Bajadas %d velas de %s %s", len(candles), symbol, timeframe)
        return candles

    def fetch_ticker(self, symbol: str) -> Ticker:
        data = self._with_retries(
            lambda: self._client.fetch_ticker(symbol),
            descripcion=f"fetch_ticker {symbol}",
        )
        return Ticker.from_ccxt(symbol, data)

    def _with_retries(self, fn, descripcion: str):
        """Ejecuta fn con reintentos y backoff exponencial ante errores de red.

        Solo reintenta errores transitorios (red, rate limit). Un error de
        'simbolo invalido' no se reintenta: fallaria igual.
        """
        ultimo_error: Exception | None = None
        for intento in range(1, self.max_retries + 1):
            try:
                return fn()
            except (ccxt.NetworkError, ccxt.DDoSProtection, ccxt.RequestTimeout) as exc:
                ultimo_error = exc
                espera = self.backoff_base * (2 ** (intento - 1))
                logger.warning(
                    "%s fallo (intento %d/%d): %s. Reintento en %.1fs",
                    descripcion,
                    intento,
                    self.max_retries,
                    exc,
                    espera,
                )
                time.sleep(espera)
            except ccxt.BaseError as exc:
                # Error no transitorio (ej. simbolo invalido): no reintentar.
                logger.error("%s fallo de forma definitiva: %s", descripcion, exc)
                raise
        # Si agotamos los reintentos:
        raise ConnectionError(
            f"{descripcion} fallo tras {self.max_retries} intentos"
        ) from ultimo_error
