"""Funciones de suavizado: SMA, EMA y RMA (Wilder).

Casi todos los indicadores se construyen promediando precios. Pero hay varias
formas de promediar, y la eleccion cambia el resultado:

  - SMA (Simple Moving Average): promedio simple. Cada vela pesa igual.
  - EMA (Exponential Moving Average): pondera mas lo reciente. Reacciona
    mas rapido a cambios de precio. alpha = 2 / (period + 1).
  - RMA / Wilder (Running Moving Average): como EMA pero mas suave.
    alpha = 1 / period. Es la que usa Wilder para RSI y ATR, y la que usa
    TradingView internamente (ta.rma). La usamos para que nuestros numeros
    coincidan con TradingView.

CONVENCION DE ALINEACION (importante y la respetan TODOS los indicadores):
cada funcion devuelve una lista de la MISMA longitud que la entrada. Las
posiciones del "periodo de calentamiento" (warm-up), donde todavia no hay
suficientes datos para calcular, valen None. Asi el indice de salida siempre
corresponde al indice de la vela de entrada: out[i] es el indicador en la vela i.
"""

from __future__ import annotations


def sma(values: list[float], period: int) -> list[float | None]:
    """Media movil simple.

    out[i] = promedio de values[i-period+1 .. i]. None hasta tener `period` datos.
    """
    if period <= 0:
        raise ValueError("period debe ser > 0")
    out: list[float | None] = [None] * len(values)
    if len(values) < period:
        return out
    # Suma deslizante para no recomputar todo en cada paso.
    ventana = sum(values[:period])
    out[period - 1] = ventana / period
    for i in range(period, len(values)):
        ventana += values[i] - values[i - period]
        out[i] = ventana / period
    return out


def ema(values: list[float], period: int) -> list[float | None]:
    """Media movil exponencial.

    Se siembra con la SMA de los primeros `period` valores (convencion estandar,
    igual que StockCharts), y luego se aplica el factor alpha = 2/(period+1).
    """
    if period <= 0:
        raise ValueError("period debe ser > 0")
    out: list[float | None] = [None] * len(values)
    if len(values) < period:
        return out
    alpha = 2 / (period + 1)
    # Semilla: SMA de los primeros `period` valores.
    prev = sum(values[:period]) / period
    out[period - 1] = prev
    for i in range(period, len(values)):
        prev = (values[i] - prev) * alpha + prev
        out[i] = prev
    return out


def rma(values: list[float], period: int) -> list[float | None]:
    """Running Moving Average de Wilder. alpha = 1/period.

    Es la base de RSI y ATR. Se siembra con la SMA de los primeros `period`.
    """
    if period <= 0:
        raise ValueError("period debe ser > 0")
    out: list[float | None] = [None] * len(values)
    if len(values) < period:
        return out
    prev = sum(values[:period]) / period
    out[period - 1] = prev
    for i in range(period, len(values)):
        prev = (prev * (period - 1) + values[i]) / period
        out[i] = prev
    return out
