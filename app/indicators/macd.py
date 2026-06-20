"""MACD — Moving Average Convergence Divergence.

Combina dos EMAs para medir MOMENTUM de tendencia. Tiene tres componentes:

  - macd_line    = EMA(rapida) - EMA(lenta)     [default 12 y 26]
       Si es positiva, la tendencia corta va mas fuerte que la larga (alcista).
  - signal_line  = EMA(macd_line, 9)            [suavizado de la macd_line]
  - histogram    = macd_line - signal_line       [acelera/desacelera el momentum]

Lectura tipica:
  - macd_line cruza por ENCIMA de signal_line -> impulso alcista (señal bullish)
  - macd_line cruza por DEBAJO de signal_line  -> impulso bajista (señal bearish)
  - histogram creciendo  -> momentum acelerando; encogiendo -> perdiendo fuerza

Igual que el RSI: es un input, no un oraculo. Da muchas señales falsas en rango.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.indicators.smoothing import ema


@dataclass
class MACDResult:
    """Resultado del MACD: tres series alineadas con la entrada (None en warm-up)."""

    macd_line: list[float | None]
    signal_line: list[float | None]
    histogram: list[float | None]


def macd(
    closes: list[float],
    fast: int = 12,
    slow: int = 26,
    signal: int = 9,
) -> MACDResult:
    """Calcula MACD, signal e histograma.

    La signal_line es una EMA de la macd_line, pero la macd_line tiene None al
    principio; calculamos la EMA de la signal solo sobre la parte ya definida y
    la volvemos a alinear con None.
    """
    if fast >= slow:
        raise ValueError("fast debe ser menor que slow")

    n = len(closes)
    ema_fast = ema(closes, fast)
    ema_slow = ema(closes, slow)

    # macd_line solo existe donde ambas EMAs existen (depende de la lenta).
    macd_line: list[float | None] = [None] * n
    for i in range(n):
        f, s = ema_fast[i], ema_slow[i]
        if f is not None and s is not None:
            macd_line[i] = f - s

    # signal_line = EMA de la macd_line, calculada sobre su parte no-None.
    definidos = [v for v in macd_line if v is not None]
    signal_vals = ema(definidos, signal)

    # Re-alineamos la signal con la posicion original de la macd_line.
    signal_line: list[float | None] = [None] * n
    primer_idx = next((i for i, v in enumerate(macd_line) if v is not None), None)
    if primer_idx is not None:
        for offset, v in enumerate(signal_vals):
            signal_line[primer_idx + offset] = v

    # histogram = macd_line - signal_line donde ambos existen.
    histogram: list[float | None] = [None] * n
    for i in range(n):
        m, sig = macd_line[i], signal_line[i]
        if m is not None and sig is not None:
            histogram[i] = m - sig

    return MACDResult(macd_line=macd_line, signal_line=signal_line, histogram=histogram)
