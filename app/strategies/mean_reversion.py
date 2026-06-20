"""Estrategia mean-reversion: comprar el miedo en un rango.

Fundamento: en mercados LATERALES (sin tendencia), el precio oscila alrededor de
un valor medio. Cuando se aleja mucho hacia abajo (sobreventa), tiende a volver
a la media. Compramos esa exageracion a la baja y vendemos al volver al centro.

OJO: esto es VENENO en una tendencia bajista (el precio sigue cayendo y tu
"barato" se hace mas barato). Por eso esta estrategia SOLO tiene sentido en
regimen de rango. El router de regimen se encarga de usarla solo ahi.

Reglas (long-only):
  - ENTRADA: RSI en sobreventa (< oversold) Y precio por debajo de la media (SMA).
  - TAKE PROFIT: la media misma (revertir = volver al centro).
  - STOP: entry - mult x ATR (si en vez de revertir, sigue cayendo, cortamos).
"""

from __future__ import annotations

from app.indicators.atr import atr
from app.indicators.ema import sma
from app.indicators.rsi import rsi
from app.models.candle import Candle
from app.models.signal import Signal, SignalDirection
from app.strategies.base import Strategy

RSI_PERIOD = 14
RSI_OVERSOLD = 30.0
SMA_PERIOD = 20
ATR_PERIOD = 14
ATR_STOP_MULT = 1.5


class MeanReversionStrategy(Strategy):
    """Reversion a la media con RSI + SMA. Pensada para rangos."""

    name = "mean_reversion"

    def __init__(
        self,
        rsi_period: int = RSI_PERIOD,
        rsi_oversold: float = RSI_OVERSOLD,
        sma_period: int = SMA_PERIOD,
        atr_period: int = ATR_PERIOD,
        atr_stop_mult: float = ATR_STOP_MULT,
    ) -> None:
        self.rsi_period = rsi_period
        self.rsi_oversold = rsi_oversold
        self.sma_period = sma_period
        self.atr_period = atr_period
        self.atr_stop_mult = atr_stop_mult
        self.min_candles = max(sma_period, rsi_period, atr_period) + 2

    def generate(self, candles: list[Candle], symbol: str, timeframe: str) -> Signal:
        if len(candles) < self.min_candles:
            return Signal(
                symbol=symbol,
                direction=SignalDirection.FLAT,
                confianza=0.0,
                por_que_no=[f"historial insuficiente ({len(candles)}/{self.min_candles})"],
                strategy_name=self.name,
            )

        closes = [c.close for c in candles]
        rsi_val = rsi(closes, self.rsi_period)[-1]
        sma_val = sma(closes, self.sma_period)[-1]
        atr_val = atr(candles, self.atr_period)[-1]
        price = candles[-1].close

        if rsi_val is None or sma_val is None or atr_val is None or atr_val <= 0:
            return Signal(
                symbol=symbol,
                direction=SignalDirection.FLAT,
                confianza=0.0,
                por_que_no=["indicadores en warm-up"],
                strategy_name=self.name,
            )

        sobreventa = rsi_val < self.rsi_oversold
        bajo_la_media = price < sma_val

        if not (sobreventa and bajo_la_media):
            por_que_no = []
            if not sobreventa:
                por_que_no.append(
                    f"RSI {rsi_val:.1f} no esta en sobreventa (<{self.rsi_oversold:.0f})"
                )
            if not bajo_la_media:
                por_que_no.append(f"precio {price:.2f} no esta bajo la media ({sma_val:.2f})")
            return Signal(
                symbol=symbol,
                direction=SignalDirection.FLAT,
                confianza=0.0,
                por_que_no=por_que_no,
                strategy_name=self.name,
            )

        entry = price
        stop = entry - self.atr_stop_mult * atr_val
        take_profit = sma_val  # objetivo: volver a la media
        # Confianza: mas sobreventa = mas confianza (hasta un tope razonable).
        confianza = round(min(1.0, (self.rsi_oversold - rsi_val) / self.rsi_oversold + 0.5), 2)

        return Signal(
            symbol=symbol,
            direction=SignalDirection.LONG,
            entry_price=round(entry, 2),
            stop_loss=round(stop, 2),
            take_profit=round(take_profit, 2),
            confianza=confianza,
            por_que_si=[
                f"RSI {rsi_val:.1f} en sobreventa",
                f"precio {entry:.2f} por debajo de la media ({sma_val:.2f})",
            ],
            por_que_no=[],
            invalidacion=f"stop en {stop:.2f} (si sigue cayendo en vez de revertir)",
            strategy_name=self.name,
        )
