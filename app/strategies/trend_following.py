"""Estrategia trend-following: ruptura de canal Donchian (estilo Turtle).

Fundamento economico: los mercados con participantes que entran tarde y en manada
generan TENDENCIAS persistentes. La idea, en una linea: comprar fuerza, cortar
las perdidas rapido y dejar correr las ganancias.

Reglas (long-only, para spot sin leverage):
  - ENTRADA: cuando el precio cierra por encima del MAXIMO de las ultimas N velas
    previas (breakout alcista). Es "comprar fuerza".
  - STOP: a `atr_stop_mult` x ATR por debajo de la entrada. Corta perdidas rapido.
  - SIN take-profit fijo: un TP fijo MATA la tendencia. Dejamos correr.
  - SALIDA (should_exit): cuando el precio cierra por debajo del MINIMO de las
    ultimas M velas (el canal se da vuelta -> la tendencia termino).

Parametros de manual (Turtle clasico usa 20/10), NO optimizados a proposito:
ajustarlos mirando el resultado seria empezar a sobreajustar.
"""

from __future__ import annotations

from app.indicators.atr import atr
from app.models.candle import Candle
from app.models.signal import Signal, SignalDirection
from app.models.trade import Trade
from app.strategies.base import Strategy

ENTRY_PERIOD = 20  # ventana del breakout (maximo de las N velas previas)
EXIT_PERIOD = 10  # ventana de salida (minimo de las M velas previas)
ATR_PERIOD = 14
ATR_STOP_MULT = 2.0
MIN_CANDLES = ENTRY_PERIOD + ATR_PERIOD + 2


class DonchianTrendStrategy(Strategy):
    """Breakout de canal Donchian, long-only."""

    name = "trend_donchian"

    def __init__(
        self,
        entry_period: int = ENTRY_PERIOD,
        exit_period: int = EXIT_PERIOD,
        atr_period: int = ATR_PERIOD,
        atr_stop_mult: float = ATR_STOP_MULT,
    ) -> None:
        self.entry_period = entry_period
        self.exit_period = exit_period
        self.atr_period = atr_period
        self.atr_stop_mult = atr_stop_mult
        self.min_candles = entry_period + atr_period + 2

    def generate(self, candles: list[Candle], symbol: str, timeframe: str) -> Signal:
        if len(candles) < self.min_candles:
            return Signal(
                symbol=symbol,
                direction=SignalDirection.FLAT,
                confianza=0.0,
                por_que_no=[f"historial insuficiente ({len(candles)}/{self.min_candles})"],
                strategy_name=self.name,
            )

        current = candles[-1]
        # Maximo de las N velas PREVIAS (excluye la actual para no mirar el futuro).
        prev = candles[-self.entry_period - 1 : -1]
        donchian_high = max(c.high for c in prev)

        if current.close <= donchian_high:
            return Signal(
                symbol=symbol,
                direction=SignalDirection.FLAT,
                confianza=0.0,
                por_que_no=[
                    f"sin breakout: cierre {current.close:.2f} <= maximo "
                    f"{self.entry_period} velas ({donchian_high:.2f})"
                ],
                strategy_name=self.name,
            )

        atr_val = atr(candles, self.atr_period)[-1]
        if atr_val is None or atr_val <= 0:
            return Signal(
                symbol=symbol,
                direction=SignalDirection.FLAT,
                confianza=0.0,
                por_que_no=["ATR no disponible"],
                strategy_name=self.name,
            )

        entry = current.close
        stop = entry - self.atr_stop_mult * atr_val
        return Signal(
            symbol=symbol,
            direction=SignalDirection.LONG,
            entry_price=round(entry, 2),
            stop_loss=round(stop, 2),
            take_profit=None,  # sin TP fijo: dejamos correr la tendencia
            confianza=0.6,
            por_que_si=[
                f"breakout: cierre {entry:.2f} > maximo {self.entry_period} velas "
                f"({donchian_high:.2f})"
            ],
            por_que_no=[],
            invalidacion=(
                f"stop a {self.atr_stop_mult}xATR ({stop:.2f}) o cierre bajo el "
                f"minimo de {self.exit_period} velas"
            ),
            strategy_name=self.name,
        )

    def should_exit(self, candles: list[Candle], trade: Trade) -> bool:
        """Salir del LONG cuando el precio cierra bajo el minimo de las M velas previas."""
        if trade.direction is not SignalDirection.LONG:
            return False
        if len(candles) < self.exit_period + 1:
            return False
        current = candles[-1]
        prev = candles[-self.exit_period - 1 : -1]
        donchian_low = min(c.low for c in prev)
        return current.close < donchian_low
