"""Tests del walk-forward analysis."""

from app.backtesting.walk_forward import _param_combos, walk_forward
from app.config import Settings
from app.strategies.trend_following import DonchianTrendStrategy
from tests.conftest import make_candles


def _settings() -> Settings:
    return Settings(_env_file=None, taker_fee=0.0, slippage_pct=0.0, cooldown_minutes=0)


def _factory(params: dict) -> DonchianTrendStrategy:
    return DonchianTrendStrategy(
        entry_period=params["entry_period"],
        exit_period=params["exit_period"],
    )


def test_param_combos_producto_cartesiano():
    grid = {"a": [1, 2], "b": [10, 20, 30]}
    combos = _param_combos(grid)
    assert len(combos) == 6  # 2 x 3
    assert {"a": 1, "b": 10} in combos
    assert {"a": 2, "b": 30} in combos


def test_param_combos_grid_vacio():
    assert _param_combos({}) == [{}]


def test_walk_forward_estructura():
    grid = {"entry_period": [10, 20], "exit_period": [5, 10]}
    candles = make_candles(600)  # 6 bloques de ~100 con 5 ventanas
    res = walk_forward(_settings(), _factory, grid, candles, "BTC/USDT", "1h", n_windows=5)

    assert len(res.windows) == 5
    for w in res.windows:
        assert "entry_period" in w.best_params
        assert "exit_period" in w.best_params
    # Las propiedades agregadas deben calcularse sin error.
    assert isinstance(res.avg_train_return, float)
    assert isinstance(res.avg_test_return, float)
    assert isinstance(res.overfitting_gap, float)
    assert res.oos_metrics is not None


def test_walk_forward_pocas_velas_falla():
    import pytest

    grid = {"entry_period": [10], "exit_period": [5]}
    with pytest.raises(ValueError):
        walk_forward(_settings(), _factory, grid, make_candles(100), "BTC/USDT", "1h", n_windows=5)


def test_walk_forward_determinista():
    grid = {"entry_period": [10, 20], "exit_period": [5, 10]}
    candles = make_candles(600)
    r1 = walk_forward(_settings(), _factory, grid, candles, "BTC/USDT", "1h", n_windows=4)
    r2 = walk_forward(_settings(), _factory, grid, candles, "BTC/USDT", "1h", n_windows=4)
    assert [w.best_params for w in r1.windows] == [w.best_params for w in r2.windows]
    assert r1.avg_test_return == r2.avg_test_return
