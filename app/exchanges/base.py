"""Capa de abstraccion de exchange.

Definimos una INTERFAZ (clase abstracta) que cualquier exchange debe cumplir.
El resto de la app habla con esta interfaz, no con Binance directamente.

Por que: si manana querés cambiar Binance por Kraken, OKX o un mock para tests,
solo escribís un nuevo adaptador que cumpla esta interfaz. Nada mas se entera.
Esto se llama "inversion de dependencias": la logica depende de una abstraccion,
no de un proveedor concreto.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.models.candle import Candle
from app.models.ticker import Ticker


class MarketDataSource(ABC):
    """Interfaz de solo-lectura de datos de mercado (datos publicos).

    Deliberadamente NO incluye metodos para operar (crear ordenes). Esta
    interfaz es de DATOS. La ejecucion de ordenes vivira en otra interfaz
    aparte (el 'broker'), y recien se conecta a un exchange real en Fase 9.
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Nombre del exchange (ej. 'binance')."""

    @abstractmethod
    def fetch_ohlcv(
        self,
        symbol: str,
        timeframe: str,
        limit: int = 500,
        since: int | None = None,
    ) -> list[Candle]:
        """Devuelve velas OHLCV validadas como modelos Candle.

        Args:
            symbol: par de trading, ej. "BTC/USDT".
            timeframe: intervalo, ej. "1h".
            limit: cantidad maxima de velas a traer.
            since: timestamp en ms desde el cual traer (None = mas recientes).
        """

    @abstractmethod
    def fetch_ticker(self, symbol: str) -> Ticker:
        """Devuelve el ticker actual (precio, bid, ask, volumen) del simbolo."""
