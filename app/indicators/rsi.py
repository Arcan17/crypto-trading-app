"""RSI — Relative Strength Index (Wilder, 1978).

Mide la velocidad y magnitud de las subidas vs bajadas recientes, en escala 0-100.

    RSI = 100 - 100 / (1 + RS)      RS = ganancia_promedio / perdida_promedio

Interpretacion HONESTA (no la del meme):
  - NO es señal de compra/venta por si solo.
  - 70 = "sobrecompra", 30 = "sobreventa": utiles en RANGO, traicioneros en TENDENCIA
    (en tendencia fuerte el RSI se queda en extremos mucho tiempo).
  - Su uso mas solido es la DIVERGENCIA precio/RSI (momentum que se agota).

Usamos el suavizado de Wilder (RMA), que es lo que usa TradingView, para que
los valores coincidan.
"""

from __future__ import annotations


def rsi(closes: list[float], period: int = 14) -> list[float | None]:
    """Calcula el RSI de una serie de cierres.

    Devuelve una lista alineada con `closes` (None durante el warm-up).
    El primer valor aparece en el indice `period` (necesita period+1 cierres).
    """
    if period <= 0:
        raise ValueError("period debe ser > 0")

    n = len(closes)
    out: list[float | None] = [None] * n
    if n < period + 1:
        return out

    # Cambios vela a vela, separados en ganancias y perdidas (ambas positivas).
    gains: list[float] = []
    losses: list[float] = []
    for i in range(1, n):
        cambio = closes[i] - closes[i - 1]
        gains.append(max(cambio, 0.0))
        losses.append(max(-cambio, 0.0))

    # Semilla: promedio simple de las primeras `period` ganancias/perdidas.
    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    out[period] = _rsi_from(avg_gain, avg_loss)

    # A partir de ahi, suavizado de Wilder (RMA).
    for j in range(period, len(gains)):
        avg_gain = (avg_gain * (period - 1) + gains[j]) / period
        avg_loss = (avg_loss * (period - 1) + losses[j]) / period
        out[j + 1] = _rsi_from(avg_gain, avg_loss)

    return out


def _rsi_from(avg_gain: float, avg_loss: float) -> float:
    """Convierte ganancia/perdida promedio en valor RSI."""
    if avg_loss == 0:
        # Sin perdidas en la ventana -> momentum maximo.
        return 100.0
    rs = avg_gain / avg_loss
    return 100.0 - (100.0 / (1.0 + rs))
