"""Tests del estado del forward test."""

from datetime import UTC, datetime, timedelta

import pytest

from app.live.session import LiveSession
from app.live.status import build_status
from app.models.signal import SignalDirection
from app.models.trade import Trade


def _closed(pnl: float, conf: float = 0.6) -> Trade:
    t = Trade(
        symbol="BTC/USDT",
        direction=SignalDirection.LONG,
        entry_price=100,
        quantity=1.0,
        signal_confianza=conf,
    )
    t.close(exit_price=100 + pnl, exit_reason="test")
    return t


def test_status_dias_y_retorno():
    now = datetime(2026, 6, 18, tzinfo=UTC)
    session = LiveSession(
        equity=1100.0,
        peak_equity=1150.0,
        starting_balance=1000.0,
        started_at=now - timedelta(days=10),
    )
    st = build_status(session, [_closed(50), _closed(50)], now=now)
    assert st.days_running == pytest.approx(10.0, abs=0.01)
    assert st.return_pct == pytest.approx(0.10)  # 1100/1000 - 1
    assert st.closed_trades == 2
    # Drawdown desde el pico 1150 hasta 1100 = ~4.3%
    assert st.drawdown == pytest.approx((1150 - 1100) / 1150)


def test_status_sin_started_at():
    session = LiveSession(equity=1000.0, peak_equity=1000.0, starting_balance=1000.0)
    st = build_status(session, [])
    assert st.days_running == 0.0
    assert st.closed_trades == 0
    assert st.return_pct == pytest.approx(0.0)


def test_status_incluye_review():
    session = LiveSession(equity=1000.0, peak_equity=1000.0, starting_balance=1000.0)
    st = build_status(session, [_closed(10), _closed(-5)])
    assert st.review.total.n == 2
