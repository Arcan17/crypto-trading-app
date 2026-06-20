"""Tests del router de regimen.

Verificamos el RUTEO: en tendencia usa trend, en rango usa mean-reversion, en la
zona gris no opera. Usamos sub-estrategias falsas para aislar la logica de ruteo
del comportamiento concreto de cada estrategia.
"""

from datetime import UTC, datetime, timedelta

from app.models.candle import Candle
from app.models.signal import Signal, SignalDirection
from app.models.trade import Trade
from app.strategies.base import Strategy
from app.strategies.regime_router import RegimeRouter


def _candles(closes: list[float]) -> list[Candle]:
    base = datetime(2024, 1, 1, tzinfo=UTC)
    return [
        Candle(
            timestamp=base + i * timedelta(hours=1),
            open=c,
            high=c + 1,
            low=c - 1,
            close=c,
            volume=100.0,
        )
        for i, c in enumerate(closes)
    ]


class _Tagged(Strategy):
    """Sub-estrategia falsa que siempre devuelve LONG con su nombre."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.exited = False

    def generate(self, candles, symbol, timeframe) -> Signal:
        return Signal(
            symbol=symbol,
            direction=SignalDirection.LONG,
            entry_price=candles[-1].close,
            stop_loss=candles[-1].close - 5,
            confianza=0.6,
            strategy_name=self.name,
        )

    def should_exit(self, candles, trade) -> bool:
        self.exited = True
        return True


def _router() -> RegimeRouter:
    return RegimeRouter(trend=_Tagged("trend_x"), mean_reversion=_Tagged("range_x"))


def test_tendencia_usa_trend():
    closes = [100 + i * 2.0 for i in range(80)]  # ADX alto
    sig = _router().generate(_candles(closes), "BTC/USDT", "1h")
    assert sig.strategy_name == "trend_x"
    assert any("TENDENCIA" in r for r in sig.por_que_si)


def test_rango_usa_mean_reversion():
    closes = [100 + (2 if i % 2 == 0 else -2) for i in range(80)]  # ADX bajo
    sig = _router().generate(_candles(closes), "BTC/USDT", "1h")
    assert sig.strategy_name == "range_x"
    assert any("RANGO" in r for r in sig.por_que_si)


def test_warmup_es_flat():
    sig = _router().generate(_candles([100.0] * 5), "BTC/USDT", "1h")
    assert sig.direction is SignalDirection.FLAT


def test_should_exit_despacha_por_nombre():
    router = _router()
    # Un trade abierto por la sub-estrategia 'trend_x' debe gestionarse con ella.
    trade = Trade(
        symbol="BTC/USDT",
        direction=SignalDirection.LONG,
        entry_price=100,
        quantity=1.0,
        strategy_name="trend_x",
    )
    assert router.should_exit(_candles([100.0] * 30), trade) is True
    assert router.trend.exited is True
    assert router.mean_reversion.exited is False
