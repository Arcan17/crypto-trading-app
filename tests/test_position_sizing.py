"""Tests de position sizing.

La fila critica: con $1000 y 1% de riesgo, arriesgar exactamente $10.
Si esta matematica falla, todo el control de riesgo es mentira.
"""

import pytest

from app.risk.position_sizing import calculate_position_size


def test_caso_canonico_1000_1pct():
    # Equity 1000, riesgo 1% -> 10$. Entry 100, stop 95 -> 5$/unidad -> 2 unidades.
    pos = calculate_position_size(equity=1000, risk_per_trade=0.01, entry_price=100, stop_loss=95)
    assert pos.risk_amount == pytest.approx(10.0)
    assert pos.quantity == pytest.approx(2.0)
    assert pos.notional == pytest.approx(200.0)
    assert pos.capped_by_equity is False


def test_stop_mas_amplio_reduce_cantidad():
    # Mismo riesgo en $, pero stop el doble de lejos -> mitad de cantidad.
    cerca = calculate_position_size(1000, 0.01, 100, 95)  # 5$/unidad
    lejos = calculate_position_size(1000, 0.01, 100, 90)  # 10$/unidad
    assert lejos.quantity == pytest.approx(cerca.quantity / 2)


def test_perdida_real_iguala_riesgo():
    # Si el stop se toca, la perdida debe ser ~ risk_amount.
    pos = calculate_position_size(1000, 0.01, 100, 95)
    perdida_si_toca_stop = pos.quantity * (100 - 95)
    assert perdida_si_toca_stop == pytest.approx(pos.risk_amount)


def test_tope_por_equity_sin_leverage():
    # Stop muy cercano -> cantidad enorme -> el tope de equity debe recortarla.
    pos = calculate_position_size(
        equity=1000,
        risk_per_trade=0.01,
        entry_price=100,
        stop_loss=99.99,
        max_position_pct=0.95,
    )
    assert pos.capped_by_equity is True
    assert pos.notional <= 1000 * 0.95 + 1e-6


def test_stop_igual_entry_falla():
    with pytest.raises(ValueError):
        calculate_position_size(1000, 0.01, 100, 100)


def test_equity_negativo_falla():
    with pytest.raises(ValueError):
        calculate_position_size(-1, 0.01, 100, 95)
