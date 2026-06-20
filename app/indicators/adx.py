"""ADX — Average Directional Index (Wilder, 1978).

Mide la FUERZA de la tendencia, NO su direccion, en escala 0-100. Es nuestro
detector de regimen:
  - ADX alto (>25)  -> hay tendencia fuerte (sirve trend-following)
  - ADX bajo (<20)  -> mercado en rango / sin direccion (sirve mean-reversion)

Como se construye (resumido):
  1. Movimiento direccional: +DM (cuanto subio el maximo) y -DM (cuanto bajo el
     minimo) respecto a la vela previa. Solo cuenta el mayor de los dos.
  2. Se suavizan +DM, -DM y el True Range con el promedio de Wilder (RMA).
  3. +DI = 100 * RMA(+DM)/RMA(TR);  -DI = 100 * RMA(-DM)/RMA(TR).
     (DI = Directional Indicator: que tan fuerte es el empuje alcista vs bajista.)
  4. DX = 100 * |+DI - -DI| / (+DI + -DI)  -> que tan unidireccional es el movimiento.
  5. ADX = RMA(DX). Suaviza el DX para dar una lectura estable de fuerza.

OJO (limitacion real): el ADX LAGEA. Confirma la tendencia DESPUES de que arranco.
Por eso el regime switching nunca es perfecto: detectas el regimen con retraso.
"""

from __future__ import annotations

from app.indicators.atr import true_range
from app.indicators.smoothing import rma
from app.models.candle import Candle


def directional_movement(candles: list[Candle]) -> tuple[list[float], list[float]]:
    """Calcula +DM y -DM por vela. La primera vela vale 0 (no hay previa)."""
    plus_dm = [0.0]
    minus_dm = [0.0]
    for i in range(1, len(candles)):
        up = candles[i].high - candles[i - 1].high
        down = candles[i - 1].low - candles[i].low
        plus_dm.append(up if (up > down and up > 0) else 0.0)
        minus_dm.append(down if (down > up and down > 0) else 0.0)
    return plus_dm, minus_dm


def adx(candles: list[Candle], period: int = 14) -> list[float | None]:
    """ADX alineado con `candles` (None durante el warm-up, ~2*period velas)."""
    n = len(candles)
    out: list[float | None] = [None] * n
    if n < period + 1:
        return out

    tr = true_range(candles)
    plus_dm, minus_dm = directional_movement(candles)

    # Suavizado de Wilder de TR, +DM y -DM.
    tr_s = rma(tr, period)
    plus_s = rma(plus_dm, period)
    minus_s = rma(minus_dm, period)

    # DX donde haya suavizados disponibles.
    dx: list[float | None] = [None] * n
    for i in range(n):
        t, p, m = tr_s[i], plus_s[i], minus_s[i]
        if t is None or p is None or m is None or t == 0:
            continue
        plus_di = 100 * p / t
        minus_di = 100 * m / t
        suma = plus_di + minus_di
        dx[i] = 100 * abs(plus_di - minus_di) / suma if suma > 0 else 0.0

    # ADX = RMA del DX (sobre la parte definida), re-alineado con None.
    definidos = [v for v in dx if v is not None]
    adx_vals = rma(definidos, period)
    primer = next((i for i, v in enumerate(dx) if v is not None), None)
    if primer is not None:
        for offset, v in enumerate(adx_vals):
            out[primer + offset] = v
    return out
