"""Tests del train/test split."""

import pytest

from app.backtesting.split import split_candles
from tests.conftest import make_candles


def test_split_70_30():
    candles = make_candles(100)
    train, test = split_candles(candles, train_frac=0.7)
    assert len(train) == 70
    assert len(test) == 30


def test_split_es_cronologico():
    candles = make_candles(100)
    train, test = split_candles(candles, train_frac=0.7)
    # El test debe ser el tramo MAS RECIENTE (despues del train).
    assert train[-1].timestamp < test[0].timestamp


def test_split_fraccion_invalida():
    with pytest.raises(ValueError):
        split_candles(make_candles(10), train_frac=1.5)


def test_slice_by_date():
    from datetime import UTC, datetime

    from app.backtesting.split import slice_by_date

    # make_candles arranca en 2024-01-01, una vela por hora.
    candles = make_candles(72)  # 3 dias
    desde = datetime(2024, 1, 2, tzinfo=UTC).date()
    hasta = datetime(2024, 1, 2, tzinfo=UTC).date()
    dia2 = slice_by_date(candles, start=desde, end=hasta)
    assert len(dia2) == 24  # solo el 2 de enero
    assert all(c.timestamp.date() == desde for c in dia2)


def test_slice_sin_filtros_devuelve_todo():
    from app.backtesting.split import slice_by_date

    candles = make_candles(10)
    assert slice_by_date(candles) == candles
