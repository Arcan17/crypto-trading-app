"""Train/test split para datos de series temporales.

Por que importa: si ajustas (o elegis) una estrategia mirando TODOS los datos,
es facil engañarte: encontras algo que funciono de casualidad en ESE historial
concreto. Eso es OVERFITTING (sobreajuste). En vivo, falla.

Defensa: dividir la historia en dos.
  - TRAIN (in-sample): donde mirás, ajustás, explorás.
  - TEST  (out-of-sample): donde NO miraste. Si la estrategia tambien funciona
    aca, es mas creible. Si funciona en train pero falla en test -> overfitting.

Clave en series temporales: el split es CRONOLOGICO, nunca aleatorio. El test
es siempre el tramo MAS RECIENTE (simula "el futuro" respecto al train).
"""

from __future__ import annotations

from datetime import date

from app.models.candle import Candle


def slice_by_date(
    candles: list[Candle], start: date | None = None, end: date | None = None
) -> list[Candle]:
    """Filtra velas por rango de fechas (inclusive), para aislar ventanas concretas.

    Util para testear un periodo especifico, como un bear market: ver si la
    estrategia preserva capital cuando el mercado de verdad cae.
    """
    out = candles
    if start is not None:
        out = [c for c in out if c.timestamp.date() >= start]
    if end is not None:
        out = [c for c in out if c.timestamp.date() <= end]
    return out


def split_candles(
    candles: list[Candle], train_frac: float = 0.7
) -> tuple[list[Candle], list[Candle]]:
    """Divide las velas cronologicamente en (train, test).

    train_frac = 0.7 -> 70% mas antiguo para train, 30% mas reciente para test.
    """
    if not (0 < train_frac < 1):
        raise ValueError("train_frac debe estar en (0, 1)")
    corte = int(len(candles) * train_frac)
    return candles[:corte], candles[corte:]
