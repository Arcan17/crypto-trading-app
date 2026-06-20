"""Volumen relativo (Relative Volume / RVOL).

Compara el volumen de la vela actual contra su promedio reciente:

    rvol = volumen_actual / SMA(volumen, period)

Para que sirve:
  - rvol = 1.0  -> volumen normal.
  - rvol > 1.5  -> volumen anormalmente alto: algo esta pasando (noticia, breakout
    real, interes institucional). Los movimientos con volumen alto son mas creibles.
  - rvol < 0.5  -> volumen bajo: movimientos poco confiables, faciles de revertir.

Regla practica: una señal de ruptura SIN volumen suele ser una trampa. El volumen
relativo ayuda a filtrar señales debiles.
"""

from __future__ import annotations

from app.indicators.smoothing import sma
from app.models.candle import Candle


def relative_volume(candles: list[Candle], period: int = 20) -> list[float | None]:
    """Volumen relativo alineado con `candles` (None durante el warm-up)."""
    volumes = [c.volume for c in candles]
    promedio = sma(volumes, period)
    out: list[float | None] = [None] * len(candles)
    for i, prom in enumerate(promedio):
        if prom is not None and prom > 0:
            out[i] = volumes[i] / prom
    return out
