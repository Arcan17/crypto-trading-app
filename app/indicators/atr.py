"""ATR — Average True Range (Wilder, 1978).

Mide la VOLATILIDAD: cuanto se mueve el precio en promedio por vela, en dolares
(no en %). NO indica direccion, solo magnitud del movimiento.

Para que sirve en esta app (clave para gestion de riesgo en Fase 4/5):
  - Colocar STOP LOSS a una distancia proporcional a la volatilidad. Un stop fijo
    de "$100" es absurdo: en un dia tranquilo es enorme, en uno volatil es ruido.
    Un stop de "1.5 x ATR" se adapta solo a las condiciones del mercado.
  - Dimensionar posiciones: mas volatilidad -> posicion mas chica para mismo riesgo.

True Range (TR) de una vela = el mayor de:
    1. high - low                  (rango de la vela)
    2. |high - cierre_anterior|    (gap al alza)
    3. |low  - cierre_anterior|    (gap a la baja)
Asi el TR captura los huecos entre velas, no solo el rango interno.
ATR = suavizado de Wilder (RMA) del True Range.
"""

from __future__ import annotations

from app.indicators.smoothing import rma
from app.models.candle import Candle


def true_range(candles: list[Candle]) -> list[float]:
    """True Range de cada vela. El primero usa solo high-low (no hay vela previa)."""
    if not candles:
        return []
    tr = [candles[0].high - candles[0].low]
    for i in range(1, len(candles)):
        h, low = candles[i].high, candles[i].low
        prev_close = candles[i - 1].close
        tr.append(
            max(
                h - low,
                abs(h - prev_close),
                abs(low - prev_close),
            )
        )
    return tr


def atr(candles: list[Candle], period: int = 14) -> list[float | None]:
    """ATR alineado con `candles` (None durante el warm-up).

    El primer valor aparece en el indice `period - 1`.
    """
    tr = true_range(candles)
    return rma(tr, period)
