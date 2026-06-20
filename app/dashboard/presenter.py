"""Logica del dashboard (sin Streamlit). Testeable.

Separamos la preparacion de datos de su renderizado. Aca armamos DataFrames y
calculamos lo que el dashboard muestra; en streamlit_app.py solo se pinta.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pandas as pd

from app.backtesting.engine import BacktestEngine, BacktestResult
from app.config import Settings
from app.indicators.ema import ema
from app.indicators.rsi import rsi
from app.indicators.snapshot import IndicatorSnapshot, compute_snapshot
from app.models.candle import Candle
from app.models.signal import Signal
from app.news.base import EventCalendar
from app.risk.risk_manager import RiskDecision, RiskManager
from app.risk.state import RiskState
from app.strategies.demo_pullback import DemoPullbackStrategy


def price_dataframe(candles: list[Candle]) -> pd.DataFrame:
    """DataFrame de velas con EMAs y RSI, listo para graficar."""
    if not candles:
        return pd.DataFrame(
            columns=["timestamp", "open", "high", "low", "close", "volume", "ema21", "ema50", "rsi"]
        )
    closes = [c.close for c in candles]
    df = pd.DataFrame(
        {
            "timestamp": [c.timestamp for c in candles],
            "open": [c.open for c in candles],
            "high": [c.high for c in candles],
            "low": [c.low for c in candles],
            "close": closes,
            "volume": [c.volume for c in candles],
            "ema21": ema(closes, 21),
            "ema50": ema(closes, 50),
            "rsi": rsi(closes, 14),
        }
    )
    return df


def equity_dataframe(result: BacktestResult) -> pd.DataFrame:
    """DataFrame de la curva de equity de un backtest (para graficar)."""
    return pd.DataFrame(
        {
            "trade": list(range(len(result.equity_curve))),
            "equity": result.equity_curve,
        }
    )


def evaluate_now(
    settings: Settings,
    candles: list[Candle],
    symbol: str,
    timeframe: str,
    calendar: EventCalendar | None = None,
    now: datetime | None = None,
) -> tuple[IndicatorSnapshot, Signal, RiskDecision]:
    """Calcula el snapshot, la señal actual y la decision de riesgo 'ahora'.

    Usa un RiskState fresco (capital inicial) para mostrar QUE decidiria el
    sistema en este momento con la ultima vela disponible.
    """
    snap = compute_snapshot(candles, symbol, timeframe, ema_slow_period=50)
    signal = DemoPullbackStrategy().generate(candles, symbol, timeframe)
    rm = RiskManager(settings, event_calendar=calendar)
    state = RiskState.initial(settings.paper_starting_balance)
    decision = rm.evaluate(signal, state, now or datetime.now(UTC), data_is_clean=True)
    return snap, signal, decision


def run_backtest(
    settings: Settings, candles: list[Candle], symbol: str, timeframe: str
) -> BacktestResult:
    """Corre el backtest de la estrategia demo sobre las velas dadas."""
    engine = BacktestEngine(settings, DemoPullbackStrategy())
    return engine.run(candles, symbol, timeframe)
