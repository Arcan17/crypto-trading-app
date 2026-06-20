"""Tests de costos de ejecucion (slippage y fees)."""

import pytest

from app.broker.costs import apply_slippage, fee


def test_slippage_comprar_es_mas_caro():
    assert apply_slippage(100, is_buy=True, slippage_pct=0.001) == pytest.approx(100.1)


def test_slippage_vender_es_mas_barato():
    assert apply_slippage(100, is_buy=False, slippage_pct=0.001) == pytest.approx(99.9)


def test_slippage_cero_no_cambia_precio():
    assert apply_slippage(100, is_buy=True, slippage_pct=0.0) == pytest.approx(100.0)


def test_fee_es_porcentaje_del_notional():
    assert fee(1000, 0.001) == pytest.approx(1.0)
