"""Tests del PaperBroker: la contabilidad de la ejecucion simulada.

Verificamos: apertura, deteccion de SL/TP, cierre, PnL con y sin costos,
actualizacion del equity y la regla anti-trampa (SL gana si ambos en la vela).
"""

from datetime import UTC, datetime, timedelta

import pytest

from app.broker.paper_broker import PaperBroker
from app.config import Settings
from app.models.candle import Candle
from app.models.signal import Signal, SignalDirection
from app.risk.state import RiskState

NOW = datetime(2026, 6, 18, 12, 0, tzinfo=UTC)


def _settings(fee=0.0, slip=0.0) -> Settings:
    return Settings(_env_file=None, taker_fee=fee, slippage_pct=slip)


def _broker(fee=0.0, slip=0.0, balance=1000.0) -> PaperBroker:
    return PaperBroker(_settings(fee, slip), RiskState.initial(balance))


def _long(entry=100.0, sl=95.0, tp=110.0) -> Signal:
    return Signal(
        symbol="BTC/USDT",
        direction=SignalDirection.LONG,
        entry_price=entry,
        stop_loss=sl,
        take_profit=tp,
        confianza=0.8,
    )


def _candle(high, low, ts=NOW) -> Candle:
    return Candle(timestamp=ts, open=low, high=high, low=low, close=(high + low) / 2, volume=10)


# --- Apertura --------------------------------------------------------------


def test_abrir_actualiza_estado():
    br = _broker()
    br.open(_long(), quantity=2.0, now=NOW)
    assert br.open_count() == 1
    assert br.state.trades_today == 1
    assert br.state.last_trade_at == NOW


def test_no_abrir_desde_flat():
    br = _broker()
    flat = Signal(symbol="BTC/USDT", direction=SignalDirection.FLAT, confianza=0.0)
    with pytest.raises(ValueError):
        br.open(flat, 1.0, NOW)


# --- Cierre por TP / SL sin costos -----------------------------------------


def test_long_gana_en_take_profit():
    br = _broker()
    br.open(_long(entry=100, sl=95, tp=110), quantity=2.0, now=NOW)
    cerrados = br.mark(_candle(high=111, low=99), now=NOW)
    assert len(cerrados) == 1
    t = cerrados[0]
    assert t.exit_reason == "take_profit"
    assert t.pnl_net == pytest.approx(20.0)  # (110-100)*2
    assert br.state.equity == pytest.approx(1020.0)


def test_long_pierde_en_stop_loss():
    br = _broker()
    br.open(_long(entry=100, sl=95, tp=110), quantity=2.0, now=NOW)
    cerrados = br.mark(_candle(high=101, low=94), now=NOW)
    assert cerrados[0].exit_reason == "stop_loss"
    assert cerrados[0].pnl_net == pytest.approx(-10.0)  # (95-100)*2
    assert br.state.equity == pytest.approx(990.0)


def test_stop_gana_si_ambos_en_la_misma_vela():
    # Vela que toca SL y TP a la vez -> debe ganar el STOP (peor caso).
    br = _broker()
    br.open(_long(entry=100, sl=95, tp=110), quantity=1.0, now=NOW)
    cerrados = br.mark(_candle(high=111, low=94), now=NOW)
    assert cerrados[0].exit_reason == "stop_loss"


def test_short_gana_cuando_baja():
    br = _broker()
    short = Signal(
        symbol="BTC/USDT",
        direction=SignalDirection.SHORT,
        entry_price=100,
        stop_loss=105,
        take_profit=90,
        confianza=0.7,
    )
    br.open(short, quantity=1.0, now=NOW)
    cerrados = br.mark(_candle(high=101, low=89), now=NOW)
    assert cerrados[0].exit_reason == "take_profit"
    assert cerrados[0].pnl_net == pytest.approx(10.0)  # (100-90)*1


def test_vela_sin_toque_no_cierra():
    br = _broker()
    br.open(_long(entry=100, sl=95, tp=110), quantity=1.0, now=NOW)
    cerrados = br.mark(_candle(high=108, low=97), now=NOW)
    assert cerrados == []
    assert br.open_count() == 1


# --- Con costos (fees + slippage) ------------------------------------------


def test_pnl_con_costos_es_menor():
    sin_costos = _broker(fee=0.0, slip=0.0)
    sin_costos.open(_long(), 2.0, NOW)
    sin_costos.mark(_candle(high=111, low=99), NOW)

    con_costos = _broker(fee=0.001, slip=0.0005)
    con_costos.open(_long(), 2.0, NOW)
    con_costos.mark(_candle(high=111, low=99), NOW)

    # Con fees y slippage el PnL neto debe ser ESTRICTAMENTE menor.
    assert con_costos.closed_trades[0].pnl_net < sin_costos.closed_trades[0].pnl_net
    assert con_costos.closed_trades[0].fees_paid > 0


# --- Estado / pico ---------------------------------------------------------


def test_peak_equity_sube_con_ganancia():
    br = _broker()
    br.open(_long(), 2.0, NOW)
    br.mark(_candle(high=111, low=99), NOW)
    assert br.state.peak_equity == pytest.approx(1020.0)
    assert br.state.daily_pnl == pytest.approx(20.0)


def test_force_close_manual():
    br = _broker()
    t = br.open(_long(entry=100, sl=95, tp=110), 1.0, NOW)
    br.force_close(t, price=105, reason="manual", now=NOW + timedelta(hours=1))
    assert t.exit_reason == "manual"
    assert br.state.equity == pytest.approx(1005.0)
