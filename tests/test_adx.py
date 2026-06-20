"""Tests del ADX (detector de regimen).

No comparamos contra un valor exacto (el ADX varia segun la fuente); probamos
PROPIEDADES: una tendencia fuerte da ADX alto, un rango lateral da ADX bajo.
"""

from datetime import UTC, datetime, timedelta

from app.indicators.adx import adx
from app.models.candle import Candle


def _candles(closes: list[float], rango=1.0) -> list[Candle]:
    base = datetime(2024, 1, 1, tzinfo=UTC)
    return [
        Candle(
            timestamp=base + i * timedelta(hours=1),
            open=c,
            high=c + rango,
            low=c - rango,
            close=c,
            volume=100.0,
        )
        for i, c in enumerate(closes)
    ]


def test_warmup_devuelve_none():
    out = adx(_candles([100.0] * 5), period=14)
    assert out[0] is None
    assert out[3] is None


def test_tendencia_fuerte_da_adx_alto():
    # Subida lineal sostenida = tendencia clara -> ADX alto.
    closes = [100 + i * 2.0 for i in range(80)]
    out = adx(_candles(closes), period=14)
    ultimo = out[-1]
    assert ultimo is not None
    assert ultimo > 40  # tendencia fuerte


def test_rango_da_adx_bajo():
    # Oscilacion lateral sin direccion -> ADX bajo.
    closes = [100 + (2 if i % 2 == 0 else -2) for i in range(80)]
    out = adx(_candles(closes), period=14)
    ultimo = out[-1]
    assert ultimo is not None
    assert ultimo < 25  # sin tendencia


def test_alineacion_misma_longitud():
    closes = [100 + i for i in range(50)]
    out = adx(_candles(closes), period=14)
    assert len(out) == 50
