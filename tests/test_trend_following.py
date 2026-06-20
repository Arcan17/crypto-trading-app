"""Tests de la estrategia trend-following (Donchian) y de las salidas por señal."""

from datetime import UTC, datetime, timedelta

from app.backtesting.engine import BacktestEngine
from app.config import Settings
from app.models.candle import Candle
from app.models.signal import Signal, SignalDirection
from app.models.trade import Trade
from app.strategies.base import Strategy
from app.strategies.trend_following import DonchianTrendStrategy
from tests.conftest import make_candles


def _candles(closes: list[float], high_off=1.0, low_off=1.0) -> list[Candle]:
    base = datetime(2024, 1, 1, tzinfo=UTC)
    out = []
    for i, c in enumerate(closes):
        out.append(
            Candle(
                timestamp=base + i * timedelta(hours=1),
                open=c,
                high=c + high_off,
                low=c - low_off,
                close=c,
                volume=100.0,
            )
        )
    return out


def test_historial_insuficiente_flat():
    sig = DonchianTrendStrategy().generate(_candles([100.0] * 10), "BTC/USDT", "1h")
    assert sig.direction is SignalDirection.FLAT


def test_breakout_genera_long_sin_tp():
    # 39 velas planas en ~100, ultima rompe hacia arriba.
    closes = [100.0] * 39 + [108.0]
    sig = DonchianTrendStrategy().generate(_candles(closes), "BTC/USDT", "1h")
    assert sig.direction is SignalDirection.LONG
    assert sig.stop_loss < sig.entry_price
    assert sig.take_profit is None  # trend following: sin TP fijo
    assert sig.por_que_si


def test_sin_breakout_flat():
    # Precio por debajo del maximo reciente -> no hay breakout.
    closes = [100.0] * 39 + [99.0]
    sig = DonchianTrendStrategy().generate(_candles(closes), "BTC/USDT", "1h")
    assert sig.direction is SignalDirection.FLAT


def _long_trade() -> Trade:
    return Trade(
        symbol="BTC/USDT",
        direction=SignalDirection.LONG,
        entry_price=100,
        quantity=1.0,
        strategy_name="trend_donchian",
    )


def test_should_exit_cuando_rompe_minimo():
    strat = DonchianTrendStrategy(exit_period=10)
    # Minimo de las 10 velas previas ~99 (low = close - 1); ultima cierra en 95.
    closes = [100.0] * 15 + [95.0]
    candles = _candles(closes)
    assert strat.should_exit(candles, _long_trade()) is True


def test_should_exit_false_si_no_rompe():
    strat = DonchianTrendStrategy(exit_period=10)
    closes = [100.0] * 16
    assert strat.should_exit(_candles(closes), _long_trade()) is False


# --- Integracion: el motor cierra por exit_signal --------------------------


class _LongThenExit(Strategy):
    name = "long_then_exit"

    def generate(self, candles, symbol, timeframe) -> Signal:
        close = candles[-1].close
        return Signal(
            symbol=symbol,
            direction=SignalDirection.LONG,
            entry_price=close,
            stop_loss=close - 50,  # lejos, no se toca en serie creciente
            take_profit=None,
            confianza=0.6,
            strategy_name=self.name,
        )

    def should_exit(self, candles, trade) -> bool:
        return True  # salir siempre en la vela siguiente a la entrada


def test_motor_cierra_por_exit_signal():
    settings = Settings(_env_file=None, taker_fee=0.0, slippage_pct=0.0, cooldown_minutes=0)
    res = BacktestEngine(settings, _LongThenExit()).run(make_candles(60), "BTC/USDT", "1h")
    assert res.metrics.n_trades > 0
    # Todas las salidas deben ser por señal de estrategia.
    assert all(t.exit_reason == "exit_signal" for t in res.trades)
