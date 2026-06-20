"""Fixtures y dobles de prueba compartidos.

Regla de oro: los tests NO tocan la red. Usamos un FakeExchange que devuelve
velas sinteticas controladas. Asi los tests son rapidos, deterministas y no
dependen de que Binance este disponible.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.exchanges.base import MarketDataSource
from app.models.candle import Candle
from app.models.ticker import Ticker


def make_candles(
    n: int,
    start: datetime | None = None,
    step: timedelta = timedelta(hours=1),
    base_price: float = 100.0,
) -> list[Candle]:
    """Genera n velas consecutivas y limpias para tests."""
    start = start or datetime(2024, 1, 1, tzinfo=UTC)
    candles = []
    for i in range(n):
        price = base_price + i
        candles.append(
            Candle(
                timestamp=start + i * step,
                open=price,
                high=price + 1,
                low=price - 1,
                close=price + 0.5,
                volume=10.0 + i,
            )
        )
    return candles


class FakeExchange(MarketDataSource):
    """Exchange de mentira: devuelve velas predefinidas, sin red."""

    def __init__(self, candles: list[Candle] | None = None) -> None:
        self._candles = candles if candles is not None else make_candles(10)

    @property
    def name(self) -> str:
        return "fake"

    def fetch_ohlcv(self, symbol, timeframe, limit=500, since=None) -> list[Candle]:
        return self._candles[:limit]

    def fetch_ticker(self, symbol) -> Ticker:
        return Ticker(
            symbol=symbol,
            timestamp=datetime(2024, 1, 1, tzinfo=UTC),
            last=100.0,
            bid=99.9,
            ask=100.1,
            volume_24h=1000.0,
        )
