"""Tests del análisis señal vs resultado real."""

import pytest

from app.analysis.signal_review import build_signal_review
from app.models.signal import SignalDirection
from app.models.trade import Trade


def _trade(pnl: float, conf: float, direction=SignalDirection.LONG) -> Trade:
    t = Trade(
        symbol="BTC/USDT",
        direction=direction,
        entry_price=100,
        quantity=1.0,
        signal_confianza=conf,
    )
    t.close(exit_price=100 + pnl, exit_reason="test")
    return t


def test_agrupa_por_confianza():
    trades = [
        _trade(10, conf=0.9),  # alta, gana
        _trade(-5, conf=0.3),  # baja, pierde
        _trade(8, conf=0.8),  # alta, gana
    ]
    review = build_signal_review(trades)
    alta = next(b for b in review.by_confidence if "alta" in b.label)
    assert alta.n == 2
    assert alta.wins == 2
    assert alta.net_pnl == pytest.approx(18)


def test_calibracion_ok():
    # A mas confianza, mejor expectancy -> calibrada.
    trades = [
        _trade(-5, conf=0.3),
        _trade(2, conf=0.6),
        _trade(10, conf=0.9),
    ]
    review = build_signal_review(trades)
    assert review.calibrated() is True


def test_calibracion_mala():
    # La alta confianza pierde y la baja gana -> NO calibrada.
    trades = [
        _trade(10, conf=0.3),
        _trade(-10, conf=0.9),
    ]
    review = build_signal_review(trades)
    assert review.calibrated() is False


def test_agrupa_por_direccion():
    trades = [
        _trade(10, conf=0.8, direction=SignalDirection.LONG),
        _trade(-5, conf=0.8, direction=SignalDirection.SHORT),
    ]
    review = build_signal_review(trades)
    labels = {b.label for b in review.by_direction}
    assert "direccion long" in labels
    assert "direccion short" in labels


def test_total():
    trades = [_trade(10, 0.8), _trade(-4, 0.8)]
    review = build_signal_review(trades)
    assert review.total.n == 2
    assert review.total.net_pnl == pytest.approx(6)


def test_review_vacio():
    review = build_signal_review([])
    assert review.total.n == 0
    assert review.calibrated() is None
