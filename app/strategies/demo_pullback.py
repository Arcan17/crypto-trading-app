"""Estrategia de DEMOSTRACION: pullback en tendencia.

⚠️  ESTO NO ES UN EDGE VALIDADO. Es un ejemplo para mostrar como se construye
    una señal EXPLICABLE combinando indicadores. NO operar con esto. Su valor
    real (si lo tiene) se medira recien en backtest (Fase 6).

La idea (clasica y facil de entender):
  - Filtro de tendencia: si el precio esta por encima de la EMA lenta, el sesgo
    es alcista. Solo buscamos LONGs (no peleamos contra la tendencia).
  - Timing: dentro de esa tendencia alcista, esperamos un RETROCESO (pullback)
    donde el RSI baja a zona neutral/baja (no comprar en sobrecompra extrema).
  - Confirmacion: volumen relativo no colapsado (movimiento con algo de interes).

Si esas condiciones se alinean -> señal LONG con stop basado en ATR y un objetivo
de 2x el riesgo (R:R = 2). Si no -> FLAT, explicando que falto.
"""

from __future__ import annotations

from app.indicators.snapshot import IndicatorSnapshot, compute_snapshot
from app.models.candle import Candle
from app.models.signal import Signal, SignalDirection
from app.strategies.base import Strategy

# Parametros de la demo (no optimizados; valores razonables de manual).
EMA_SLOW = 50
RSI_PERIOD = 14
ATR_PERIOD = 14
RSI_PULLBACK_MIN = 40.0  # el RSI debe estar en esta banda para considerar entrada
RSI_PULLBACK_MAX = 55.0
ATR_STOP_MULT = 1.5  # stop a 1.5 x ATR por debajo de la entrada
RR_TARGET = 2.0  # take profit = 2 x riesgo
MIN_CANDLES = EMA_SLOW + 5


class DemoPullbackStrategy(Strategy):
    """Demo de confluencia: pullback alcista. Solo ilustrativa."""

    name = "demo_pullback"

    def generate(self, candles: list[Candle], symbol: str, timeframe: str) -> Signal:
        if len(candles) < MIN_CANDLES:
            return Signal(
                symbol=symbol,
                direction=SignalDirection.FLAT,
                confianza=0.0,
                por_que_no=[f"historial insuficiente: {len(candles)}/{MIN_CANDLES} velas"],
                strategy_name=self.name,
            )

        snap = compute_snapshot(
            candles,
            symbol,
            timeframe,
            rsi_period=RSI_PERIOD,
            ema_slow_period=EMA_SLOW,
            atr_period=ATR_PERIOD,
        )
        return self._build_signal(snap)

    def _build_signal(self, snap: IndicatorSnapshot) -> Signal:
        por_que_si: list[str] = []
        por_que_no: list[str] = []

        # Si algun indicador clave no esta listo, no opinamos.
        if snap.ema_slow is None or snap.rsi is None or snap.atr is None:
            return Signal(
                symbol=snap.symbol,
                direction=SignalDirection.FLAT,
                confianza=0.0,
                por_que_no=["indicadores aun en warm-up"],
                strategy_name=self.name,
            )

        en_tendencia_alcista = snap.close > snap.ema_slow
        rsi_en_pullback = RSI_PULLBACK_MIN <= snap.rsi <= RSI_PULLBACK_MAX
        volumen_ok = snap.rel_volume is None or snap.rel_volume >= 0.5

        # --- Razones a favor / en contra ---
        if en_tendencia_alcista:
            por_que_si.append(
                f"precio {snap.close:.2f} por encima de EMA{EMA_SLOW} "
                f"{snap.ema_slow:.2f} (tendencia alcista)"
            )
        else:
            por_que_no.append(
                f"precio {snap.close:.2f} por DEBAJO de EMA{EMA_SLOW} "
                f"{snap.ema_slow:.2f} (no hay tendencia alcista)"
            )

        if rsi_en_pullback:
            por_que_si.append(
                f"RSI {snap.rsi:.1f} en zona de pullback [{RSI_PULLBACK_MIN:.0f}-"
                f"{RSI_PULLBACK_MAX:.0f}] (retroceso, no sobrecompra)"
            )
        elif snap.rsi > RSI_PULLBACK_MAX:
            por_que_no.append(f"RSI {snap.rsi:.1f} demasiado alto (posible sobrecompra)")
        else:
            por_que_no.append(f"RSI {snap.rsi:.1f} demasiado bajo (momentum debil)")

        if not volumen_ok:
            por_que_no.append(
                f"volumen relativo bajo ({snap.rel_volume:.2f}): movimiento poco creible"
            )

        # --- Decision ---
        entrar = en_tendencia_alcista and rsi_en_pullback and volumen_ok
        if not entrar:
            return Signal(
                symbol=snap.symbol,
                direction=SignalDirection.FLAT,
                confianza=0.0,
                por_que_si=por_que_si,
                por_que_no=por_que_no,
                invalidacion=None,
                strategy_name=self.name,
            )

        # Niveles basados en ATR (volatilidad), no en numeros arbitrarios.
        entry = snap.close
        riesgo = ATR_STOP_MULT * snap.atr
        stop_loss = entry - riesgo
        take_profit = entry + RR_TARGET * riesgo

        # Confianza simple: proporcional a cuantas condiciones se cumplieron.
        condiciones = [en_tendencia_alcista, rsi_en_pullback, volumen_ok]
        confianza = round(sum(condiciones) / len(condiciones), 2)

        return Signal(
            symbol=snap.symbol,
            direction=SignalDirection.LONG,
            entry_price=round(entry, 2),
            stop_loss=round(stop_loss, 2),
            take_profit=round(take_profit, 2),
            confianza=confianza,
            por_que_si=por_que_si,
            por_que_no=por_que_no,
            invalidacion=(
                f"cierre por debajo de EMA{EMA_SLOW} ({snap.ema_slow:.2f}) o "
                f"toque del stop en {stop_loss:.2f}"
            ),
            strategy_name=self.name,
        )
