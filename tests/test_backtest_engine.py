"""Tests del motor de backtest.

Lo critico: la disciplina temporal (no look-ahead). Usamos una estrategia
controlable y verificamos que toda salida ocurre en una vela POSTERIOR a la
entrada, nunca en la misma.
"""

import pytest

from app.backtesting.engine import BacktestEngine
from app.config import Settings
from app.models.candle import Candle
from app.models.signal import Signal, SignalDirection
from app.strategies.base import Strategy
from tests.conftest import make_candles


class _AlwaysLong(Strategy):
    """Estrategia de prueba: siempre propone LONG (entry=cierre, SL -5, TP +10)."""

    name = "always_long"

    def generate(self, candles: list[Candle], symbol: str, timeframe: str) -> Signal:
        if len(candles) < 2:
            return Signal(symbol=symbol, direction=SignalDirection.FLAT, confianza=0.0)
        close = candles[-1].close
        return Signal(
            symbol=symbol,
            direction=SignalDirection.LONG,
            entry_price=close,
            stop_loss=close - 5,
            take_profit=close + 10,
            confianza=0.9,
            strategy_name=self.name,
        )


def _settings() -> Settings:
    # Sin costos para que las cuentas sean limpias; cooldown 0 para no bloquear.
    return Settings(_env_file=None, taker_fee=0.0, slippage_pct=0.0, cooldown_minutes=0)


def test_backtest_genera_trades():
    candles = make_candles(120)  # serie creciente -> los LONG tocan TP
    engine = BacktestEngine(_settings(), _AlwaysLong())
    res = engine.run(candles, "BTC/USDT", "1h")
    assert res.metrics.n_trades > 0
    assert res.candles_processed == 120


def test_no_lookahead_salida_posterior_a_entrada():
    candles = make_candles(120)
    res = BacktestEngine(_settings(), _AlwaysLong()).run(candles, "BTC/USDT", "1h")
    # Cada trade debe cerrarse en una vela POSTERIOR a la de apertura.
    for t in res.trades:
        assert t.opened_at < t.closed_at, "salida en la misma vela o anterior = look-ahead"


def test_una_sola_posicion_a_la_vez():
    # Si abriera multiples a la vez, el equity no cuadraria con el conteo de trades.
    candles = make_candles(120)
    res = BacktestEngine(_settings(), _AlwaysLong()).run(candles, "BTC/USDT", "1h")
    # final_equity = inicial + suma de pnl_net (una posicion a la vez, contabilidad limpia)
    suma_pnl = sum(t.pnl_net for t in res.trades)
    assert res.final_equity == pytest.approx(res.starting_balance + suma_pnl)


def test_buy_hold_benchmark():
    # make_candles sube de forma constante: el buy & hold debe ser positivo.
    candles = make_candles(120)
    res = BacktestEngine(_settings(), _AlwaysLong()).run(candles, "BTC/USDT", "1h")
    esperado = candles[-1].close / candles[0].close - 1.0
    assert res.buy_hold_return_pct == pytest.approx(esperado)
    assert isinstance(res.beats_buy_hold, bool)


def test_metricas_ajustadas_por_riesgo():
    candles = make_candles(120)
    res = BacktestEngine(_settings(), _AlwaysLong()).run(candles, "BTC/USDT", "1h")
    # Las propiedades de riesgo deben existir y ser coherentes.
    assert res.buy_hold_max_drawdown >= 0.0
    assert isinstance(res.calmar, float)
    assert isinstance(res.beats_buy_hold_risk_adjusted, bool)


def test_estrategia_flat_no_opera():
    class _AlwaysFlat(Strategy):
        name = "flat"

        def generate(self, candles, symbol, timeframe):
            return Signal(symbol=symbol, direction=SignalDirection.FLAT, confianza=0.0)

    res = BacktestEngine(_settings(), _AlwaysFlat()).run(make_candles(50), "BTC/USDT", "1h")
    assert res.metrics.n_trades == 0
