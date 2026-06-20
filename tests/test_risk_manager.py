"""Tests del Risk Manager: cada regla de defensa, aislada.

Verificamos que cada limite RECHAZA cuando debe y APRUEBA cuando todo esta bien.
Estos tests son el contrato de seguridad del sistema.
"""

from datetime import UTC, datetime, timedelta

import pytest

from app.config import Settings
from app.models.signal import Signal, SignalDirection
from app.news.base import EconomicEvent, EventCalendar, EventImpact
from app.risk.risk_manager import RiskManager
from app.risk.state import RiskState

NOW = datetime(2026, 6, 18, 12, 0, tzinfo=UTC)


def _settings(**over) -> Settings:
    return Settings(_env_file=None, **over)


def _long_signal(entry=100.0, stop=95.0, tp=110.0) -> Signal:
    return Signal(
        symbol="BTC/USDT",
        direction=SignalDirection.LONG,
        entry_price=entry,
        stop_loss=stop,
        take_profit=tp,
        confianza=0.8,
        strategy_name="test",
    )


def _state() -> RiskState:
    return RiskState.initial(1000.0)


class _FakeCalendar(EventCalendar):
    def __init__(self, events):
        self._events = events

    def all_events(self):
        return self._events


# --- Caso feliz ------------------------------------------------------------


def test_aprueba_señal_valida():
    rm = RiskManager(_settings())
    dec = rm.evaluate(_long_signal(), _state(), NOW)
    assert dec.approved is True
    assert dec.quantity == pytest.approx(2.0)  # 1000*1% / (100-95) = 2


# --- Cada defensa rechaza cuando debe --------------------------------------


def test_rechaza_señal_flat():
    rm = RiskManager(_settings())
    flat = Signal(symbol="BTC/USDT", direction=SignalDirection.FLAT, confianza=0.0)
    dec = rm.evaluate(flat, _state(), NOW)
    assert dec.approved is False
    assert any("FLAT" in r for r in dec.reasons)


def test_rechaza_datos_sucios():
    rm = RiskManager(_settings())
    dec = rm.evaluate(_long_signal(), _state(), NOW, data_is_clean=False)
    assert dec.approved is False
    assert any("no confiables" in r for r in dec.reasons)


def test_rechaza_por_kill_switch():
    rm = RiskManager(_settings(kill_switch_drawdown=0.20))
    st = _state()
    st.equity = 750  # drawdown 25% desde peak 1000 -> dispara kill-switch
    dec = rm.evaluate(_long_signal(), st, NOW)
    assert dec.approved is False
    assert any("kill-switch" in r for r in dec.reasons)
    assert st.kill_switch_triggered is True


def test_rechaza_por_perdida_diaria():
    rm = RiskManager(_settings(max_daily_loss=0.03))
    st = _state()
    st.current_day = NOW.date()  # mismo dia, para que roll_day no resetee
    st.daily_pnl = -31  # > 3% de 1000
    dec = rm.evaluate(_long_signal(), st, NOW)
    assert dec.approved is False
    assert any("perdida diaria" in r for r in dec.reasons)


def test_rechaza_por_max_trades():
    rm = RiskManager(_settings(max_trades_per_day=3))
    st = _state()
    st.current_day = NOW.date()
    st.trades_today = 3
    dec = rm.evaluate(_long_signal(), st, NOW)
    assert dec.approved is False
    assert any("trades diarios" in r for r in dec.reasons)


def test_rechaza_por_cooldown():
    rm = RiskManager(_settings(cooldown_minutes=15))
    st = _state()
    st.current_day = NOW.date()
    st.last_trade_at = NOW - timedelta(minutes=5)  # hace solo 5 min
    dec = rm.evaluate(_long_signal(), st, NOW)
    assert dec.approved is False
    assert any("cooldown" in r for r in dec.reasons)


def test_rechaza_señal_sin_stop():
    rm = RiskManager(_settings())
    sig = Signal(
        symbol="BTC/USDT",
        direction=SignalDirection.LONG,
        entry_price=100,
        stop_loss=None,
        confianza=0.5,
    )
    dec = rm.evaluate(sig, _state(), NOW)
    assert dec.approved is False
    assert any("stop_loss" in r for r in dec.reasons)


# --- Event-risk gate (noticias) -------------------------------------------


def test_event_gate_rechaza_cerca_de_evento_alto_impacto():
    evento = EconomicEvent(
        name="FOMC", timestamp=NOW + timedelta(minutes=30), impact=EventImpact.HIGH
    )
    rm = RiskManager(_settings(event_block_minutes=60), _FakeCalendar([evento]))
    dec = rm.evaluate(_long_signal(), _state(), NOW)
    assert dec.approved is False
    assert any("event-risk" in r for r in dec.reasons)


def test_event_gate_permite_lejos_del_evento():
    evento = EconomicEvent(name="FOMC", timestamp=NOW + timedelta(hours=5), impact=EventImpact.HIGH)
    rm = RiskManager(_settings(event_block_minutes=60), _FakeCalendar([evento]))
    dec = rm.evaluate(_long_signal(), _state(), NOW)
    assert dec.approved is True


def test_event_gate_ignora_impacto_medio():
    evento = EconomicEvent(
        name="jobless claims",
        timestamp=NOW + timedelta(minutes=10),
        impact=EventImpact.MEDIUM,
    )
    rm = RiskManager(_settings(event_block_minutes=60), _FakeCalendar([evento]))
    dec = rm.evaluate(_long_signal(), _state(), NOW)
    assert dec.approved is True  # solo los de ALTO impacto bloquean
