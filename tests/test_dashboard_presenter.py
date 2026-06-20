"""Tests de la logica del dashboard (presenter)."""

from app.config import Settings
from app.dashboard.presenter import (
    equity_dataframe,
    evaluate_now,
    price_dataframe,
    run_backtest,
)
from tests.conftest import make_candles


def _settings() -> Settings:
    return Settings(_env_file=None, taker_fee=0.0, slippage_pct=0.0)


def test_price_dataframe_columnas_y_largo():
    df = price_dataframe(make_candles(60))
    assert len(df) == 60
    for col in ("timestamp", "close", "ema21", "ema50", "rsi"):
        assert col in df.columns


def test_price_dataframe_vacio():
    df = price_dataframe([])
    assert df.empty
    assert "close" in df.columns  # estructura presente aunque vacia


def test_evaluate_now_devuelve_señal_y_decision():
    candles = make_candles(80)
    snap, signal, decision = evaluate_now(_settings(), candles, "BTC/USDT", "1h")
    assert snap.symbol == "BTC/USDT"
    assert signal.strategy_name == "demo_pullback"
    # La decision debe estar definida (aprobada o no, con razones).
    assert isinstance(decision.approved, bool)
    assert decision.reasons


def test_equity_dataframe_coincide_con_curva():
    candles = make_candles(120)
    res = run_backtest(_settings(), candles, "BTC/USDT", "1h")
    df = equity_dataframe(res)
    assert len(df) == len(res.equity_curve)
    assert df["equity"].iloc[0] == res.starting_balance
