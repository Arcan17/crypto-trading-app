"""Tests de los modelos de dominio: Candle, Signal, Trade.

Probamos invariantes (datos imposibles deben fallar) y la contabilidad
(PnL con fees, R:R). Esta logica decide cuanto dinero simulado se gana
o pierde, asi que tiene que estar blindada con tests.
"""

import pytest
from pydantic import ValidationError

from app.models.candle import Candle
from app.models.signal import Signal, SignalDirection
from app.models.trade import Trade, TradeStatus

# --- Candle ---------------------------------------------------------------


def test_candle_desde_ccxt():
    row = [1_700_000_000_000, 100.0, 110.0, 95.0, 105.0, 1234.5]
    c = Candle.from_ccxt(row)
    assert c.open == 100.0
    assert c.high == 110.0
    assert c.volume == 1234.5


def test_candle_high_menor_que_low_falla():
    with pytest.raises(ValidationError):
        Candle(timestamp="2024-01-01T00:00:00Z", open=100, high=90, low=95, close=98, volume=10)


def test_candle_precio_cero_falla():
    with pytest.raises(ValidationError):
        Candle(timestamp="2024-01-01T00:00:00Z", open=0, high=110, low=95, close=105, volume=10)


# --- Signal ---------------------------------------------------------------


def test_signal_flat_no_es_accionable():
    s = Signal(symbol="BTC/USDT", direction=SignalDirection.FLAT, confianza=0.0)
    assert s.is_actionable is False


def test_signal_risk_reward():
    # LONG: entry 100, SL 95 (riesgo 5), TP 110 (beneficio 10) -> R:R = 2.0
    s = Signal(
        symbol="BTC/USDT",
        direction=SignalDirection.LONG,
        entry_price=100,
        stop_loss=95,
        take_profit=110,
        confianza=0.7,
    )
    assert s.risk_reward == 2.0
    assert s.is_actionable is True


def test_signal_confianza_fuera_de_rango_falla():
    with pytest.raises(ValidationError):
        Signal(symbol="BTC/USDT", direction=SignalDirection.LONG, confianza=1.5)


# --- Trade ----------------------------------------------------------------


def test_trade_pnl_long_ganador_con_fees():
    # LONG 0.1 unidades, entry 100, exit 110 -> bruto = (110-100)*0.1 = 1.0
    t = Trade(
        symbol="BTC/USDT",
        direction=SignalDirection.LONG,
        entry_price=100,
        quantity=0.1,
    )
    t.close(exit_price=110, exit_reason="take_profit", fees=0.2)
    assert t.status is TradeStatus.CLOSED
    assert t.pnl_gross == pytest.approx(1.0)
    assert t.pnl_net == pytest.approx(0.8)  # 1.0 - 0.2 de fees


def test_trade_pnl_short_ganador():
    # SHORT gana cuando el precio baja: entry 100, exit 90 -> bruto = 10*0.1 = 1.0
    t = Trade(
        symbol="BTC/USDT",
        direction=SignalDirection.SHORT,
        entry_price=100,
        quantity=0.1,
    )
    t.close(exit_price=90, exit_reason="take_profit")
    assert t.pnl_gross == pytest.approx(1.0)


def test_trade_no_se_cierra_dos_veces():
    t = Trade(symbol="BTC/USDT", direction=SignalDirection.LONG, entry_price=100, quantity=0.1)
    t.close(exit_price=110, exit_reason="manual")
    with pytest.raises(ValueError):
        t.close(exit_price=120, exit_reason="manual")
