"""Snapshot de indicadores: calcula todos los indicadores y toma su valor actual.

En vez de andar pasando 6 listas por todos lados, calculamos todo de una y
empaquetamos los valores de la ULTIMA vela en un objeto. Asi una estrategia
recibe una "foto" del estado tecnico del mercado en este instante.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from app.indicators.atr import atr
from app.indicators.ema import ema
from app.indicators.macd import macd
from app.indicators.rsi import rsi
from app.indicators.volume import relative_volume
from app.indicators.vwap import vwap
from app.models.candle import Candle


@dataclass
class IndicatorSnapshot:
    """Valores de los indicadores en la ultima vela de la serie."""

    symbol: str
    timeframe: str
    timestamp: datetime
    close: float

    rsi: float | None
    ema_fast: float | None
    ema_slow: float | None
    atr: float | None
    vwap: float | None
    rel_volume: float | None
    macd_line: float | None
    macd_signal: float | None
    macd_hist: float | None

    def as_dict(self) -> dict[str, object]:
        """Para loggear/auditar de forma compacta."""
        return {
            "symbol": self.symbol,
            "timeframe": self.timeframe,
            "timestamp": self.timestamp.isoformat(),
            "close": round(self.close, 2),
            "rsi": _r(self.rsi),
            "ema_fast": _r(self.ema_fast),
            "ema_slow": _r(self.ema_slow),
            "atr": _r(self.atr),
            "vwap": _r(self.vwap),
            "rel_volume": _r(self.rel_volume, 2),
            "macd_hist": _r(self.macd_hist, 4),
        }


def _r(v: float | None, nd: int = 2) -> float | None:
    return round(v, nd) if v is not None else None


def compute_snapshot(
    candles: list[Candle],
    symbol: str,
    timeframe: str,
    rsi_period: int = 14,
    ema_fast_period: int = 21,
    ema_slow_period: int = 50,
    atr_period: int = 14,
    vol_period: int = 20,
) -> IndicatorSnapshot:
    """Calcula todos los indicadores y devuelve el snapshot de la ultima vela."""
    if not candles:
        raise ValueError("no hay velas para calcular indicadores")

    closes = [c.close for c in candles]
    rsi_v = rsi(closes, rsi_period)
    ema_f = ema(closes, ema_fast_period)
    ema_s = ema(closes, ema_slow_period)
    atr_v = atr(candles, atr_period)
    vwap_v = vwap(candles)
    rvol = relative_volume(candles, vol_period)
    macd_r = macd(closes)

    last = -1
    return IndicatorSnapshot(
        symbol=symbol,
        timeframe=timeframe,
        timestamp=candles[last].timestamp,
        close=candles[last].close,
        rsi=rsi_v[last],
        ema_fast=ema_f[last],
        ema_slow=ema_s[last],
        atr=atr_v[last],
        vwap=vwap_v[last],
        rel_volume=rvol[last],
        macd_line=macd_r.macd_line[last],
        macd_signal=macd_r.signal_line[last],
        macd_hist=macd_r.histogram[last],
    )
