"""EMA — Exponential Moving Average.

Que es: un promedio del precio que pondera mas las velas recientes. Sirve para
ver la TENDENCIA suavizando el ruido. Si el precio esta por encima de su EMA,
el sesgo de corto plazo es alcista; por debajo, bajista.

Uso tipico: cruces de EMAs (ej. EMA rapida cruza por encima de EMA lenta =
posible inicio de tendencia alcista). Periodos comunes: 9, 21, 50, 200.

La implementacion vive en smoothing.py; aca solo re-exportamos para que el
modulo de cada indicador sea su "puerta de entrada" obvia.
"""

from __future__ import annotations

from app.indicators.smoothing import ema, sma

__all__ = ["ema", "sma"]
