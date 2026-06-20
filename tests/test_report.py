"""Tests del reporte de trades."""

import pytest

from app.broker.report import build_report
from app.models.signal import SignalDirection
from app.models.trade import Trade


def _closed_trade(entry, exit_price, qty=1.0, fee=0.0) -> Trade:
    t = Trade(
        symbol="BTC/USDT",
        direction=SignalDirection.LONG,
        entry_price=entry,
        quantity=qty,
    )
    t.close(exit_price=exit_price, exit_reason="test", fees=fee)
    return t


def test_reporte_vacio():
    rep = build_report([])
    assert rep.n_trades == 0
    assert "Sin trades" in rep.summary()


def test_reporte_cuenta_wins_y_losses():
    trades = [
        _closed_trade(100, 110),  # +10 win
        _closed_trade(100, 90),  # -10 loss
        _closed_trade(100, 105),  # +5 win
    ]
    rep = build_report(trades)
    assert rep.n_trades == 3
    assert rep.wins == 2
    assert rep.losses == 1
    assert rep.win_rate == pytest.approx(2 / 3)
    assert rep.net_pnl == pytest.approx(5.0)  # 10 - 10 + 5


def test_reporte_incluye_fees():
    trades = [_closed_trade(100, 110, fee=1.0)]
    rep = build_report(trades)
    assert rep.total_fees == pytest.approx(1.0)
    assert rep.net_pnl == pytest.approx(9.0)  # 10 bruto - 1 fee


def test_reporte_ignora_abiertos():
    abierto = Trade(
        symbol="BTC/USDT", direction=SignalDirection.LONG, entry_price=100, quantity=1.0
    )
    rep = build_report([abierto, _closed_trade(100, 110)])
    assert rep.n_trades == 1  # solo el cerrado
