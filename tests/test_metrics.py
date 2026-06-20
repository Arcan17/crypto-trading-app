"""Tests de las metricas de backtest.

Construimos trades con PnL conocido y verificamos cada metrica a mano.
"""

import math

import pytest

from app.backtesting.metrics import compute_metrics, max_drawdown
from app.models.signal import SignalDirection
from app.models.trade import Trade


def _trade(pnl: float) -> Trade:
    """Trade LONG cerrado con un PnL neto exacto (entry 100, qty 1, sin fees)."""
    t = Trade(symbol="BTC/USDT", direction=SignalDirection.LONG, entry_price=100, quantity=1.0)
    t.close(exit_price=100 + pnl, exit_reason="test")
    return t


def test_metricas_vacias():
    m = compute_metrics([], 1000)
    assert m.n_trades == 0
    assert "Sin trades" in m.summary()


def test_profit_factor():
    # Ganancias 10+5=15, perdidas 10 -> PF = 1.5
    m = compute_metrics([_trade(10), _trade(-10), _trade(5)], 1000)
    assert m.profit_factor == pytest.approx(1.5)
    assert m.wins == 2
    assert m.losses == 1


def test_profit_factor_sin_perdidas_es_inf():
    m = compute_metrics([_trade(10), _trade(5)], 1000)
    assert math.isinf(m.profit_factor)


def test_expectancy():
    # PnL neto total = 5, sobre 3 trades -> expectancy ~1.67
    m = compute_metrics([_trade(10), _trade(-10), _trade(5)], 1000)
    assert m.expectancy == pytest.approx(5 / 3)


def test_return_pct():
    m = compute_metrics([_trade(50)], 1000)
    assert m.return_pct == pytest.approx(0.05)  # 50/1000


def test_max_drawdown():
    # Curva: 1000 -> 1200 -> 900. Peak 1200, valle 900 -> DD = 300/1200 = 25%
    frac, absoluto = max_drawdown([1000, 1200, 900])
    assert frac == pytest.approx(0.25)
    assert absoluto == pytest.approx(300)


def test_max_losing_streak():
    # Secuencia: W L L L W L -> racha maxima de perdidas = 3
    trades = [_trade(5), _trade(-1), _trade(-1), _trade(-1), _trade(5), _trade(-1)]
    m = compute_metrics(trades, 1000)
    assert m.max_losing_streak == 3
