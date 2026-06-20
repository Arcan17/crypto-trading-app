"""VWAP — Volume Weighted Average Price.

Es el precio promedio al que se negocio un activo, PONDERADO por volumen. Las
velas con mucho volumen pesan mas que las de poco volumen.

    precio_tipico = (high + low + close) / 3
    VWAP = suma(precio_tipico * volumen) / suma(volumen)   [acumulado]

Para que sirve:
  - Es la referencia que miran los traders institucionales: ¿estoy comprando
    por encima o por debajo del precio "justo" ponderado por volumen?
  - Precio por encima del VWAP = los compradores tienen control (sesgo alcista).
  - Suele actuar como soporte/resistencia dinamico.

CAVEAT IMPORTANTE: el VWAP "de verdad" se RESETEA cada sesion (normalmente cada
dia), porque mide el dia de trading. Esta version es acumulativa sobre la ventana
que le pases. Cuando hagamos VWAP intradiario por sesion, lo reseteamos por dia.
"""

from __future__ import annotations

from app.models.candle import Candle


def vwap(candles: list[Candle]) -> list[float | None]:
    """VWAP acumulativo alineado con `candles`.

    No tiene warm-up real: out[0] ya es el precio tipico de la primera vela.
    Devuelve None solo si el volumen acumulado es cero (caso degenerado).
    """
    out: list[float | None] = [None] * len(candles)
    pv_acum = 0.0  # suma de precio_tipico * volumen
    vol_acum = 0.0  # suma de volumen
    for i, c in enumerate(candles):
        precio_tipico = (c.high + c.low + c.close) / 3
        pv_acum += precio_tipico * c.volume
        vol_acum += c.volume
        out[i] = pv_acum / vol_acum if vol_acum > 0 else None
    return out
