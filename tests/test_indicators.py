"""Tests de indicadores.

Estrategia de validacion:
  - RSI: contra el dataset canonico de Wilder/StockCharts (mismo metodo que
    TradingView). Tolerancia 0.15 por el redondeo intermedio de la fuente.
  - El resto: propiedades deterministas que sabemos a mano (serie constante,
    rango constante, etc.). Si un indicador rompe estas, esta mal.
"""

import pytest

from app.indicators.atr import atr, true_range
from app.indicators.ema import ema, sma
from app.indicators.macd import macd
from app.indicators.rsi import rsi
from app.indicators.volume import relative_volume
from app.indicators.vwap import vwap
from tests.conftest import make_candles

# Dataset canonico de Wilder / StockCharts.
WILDER_CLOSES = [
    44.34,
    44.09,
    44.15,
    43.61,
    44.33,
    44.83,
    45.10,
    45.42,
    45.84,
    46.08,
    45.89,
    46.03,
    45.61,
    46.28,
    46.28,
    46.00,
    46.03,
    46.41,
    46.22,
    45.64,
    46.21,
    46.25,
    45.71,
    46.45,
    45.78,
    45.35,
    44.03,
    44.18,
    44.22,
    44.57,
    43.42,
    42.66,
    43.13,
]
WILDER_RSI_PUBLICADO = [70.53, 66.32, 66.55, 69.41, 66.36]


# --- Alineacion (convencion compartida) -----------------------------------


def test_sma_alineacion_y_warmup():
    out = sma([1, 2, 3, 4, 5], period=3)
    assert len(out) == 5
    assert out[:2] == [None, None]  # warm-up
    assert out[2] == pytest.approx(2.0)  # (1+2+3)/3
    assert out[4] == pytest.approx(4.0)  # (3+4+5)/3


def test_ema_serie_constante_es_constante():
    out = ema([5.0] * 30, period=10)
    # Tras el warm-up, la EMA de una serie constante es esa constante.
    assert out[-1] == pytest.approx(5.0)


# --- RSI contra referencia -------------------------------------------------


def test_rsi_primer_valor_aparece_en_indice_period():
    out = rsi(WILDER_CLOSES, 14)
    assert out[13] is None
    assert out[14] is not None


def test_rsi_coincide_con_wilder():
    out = rsi(WILDER_CLOSES, 14)
    calculados = [v for v in out if v is not None]
    for calc, publicado in zip(calculados[:5], WILDER_RSI_PUBLICADO, strict=True):
        assert calc == pytest.approx(publicado, abs=0.15)


def test_rsi_solo_subidas_da_100():
    closes = [float(i) for i in range(1, 30)]  # serie estrictamente creciente
    out = rsi(closes, 14)
    assert out[-1] == pytest.approx(100.0)


# --- ATR -------------------------------------------------------------------


def test_true_range_primera_vela_es_rango():
    candles = make_candles(3)  # high-low = 2 en cada vela de make_candles
    tr = true_range(candles)
    assert tr[0] == pytest.approx(2.0)


def test_atr_rango_constante():
    # make_candles: cada vela tiene high=price+1, low=price-1 -> rango 2.
    # Sin gaps grandes, el ATR converge al rango tipico.
    candles = make_candles(50)
    out = atr(candles, 14)
    assert out[13] is not None
    assert out[-1] == pytest.approx(2.0, abs=0.5)


# --- MACD ------------------------------------------------------------------


def test_macd_serie_constante_es_cero():
    closes = [100.0] * 60
    res = macd(closes)
    # Con precio constante, ambas EMAs son iguales -> macd_line = 0, histograma = 0.
    assert res.macd_line[-1] == pytest.approx(0.0)
    assert res.histogram[-1] == pytest.approx(0.0)


def test_macd_longitudes_alineadas():
    closes = [float(i) for i in range(100)]
    res = macd(closes)
    assert len(res.macd_line) == 100
    assert len(res.signal_line) == 100
    assert len(res.histogram) == 100


# --- VWAP ------------------------------------------------------------------


def test_vwap_precio_constante():
    from datetime import UTC, datetime

    from app.models.candle import Candle

    candles = [
        Candle(
            timestamp=datetime(2024, 1, 1, i, tzinfo=UTC),
            open=100,
            high=100,
            low=100,
            close=100,
            volume=10,
        )
        for i in range(5)
    ]
    out = vwap(candles)
    # Precio tipico siempre 100 -> VWAP siempre 100.
    assert all(v == pytest.approx(100.0) for v in out)


# --- Volumen relativo ------------------------------------------------------


def test_relative_volume_constante_es_uno():
    from datetime import UTC, datetime, timedelta

    from app.models.candle import Candle

    base = datetime(2024, 1, 1, tzinfo=UTC)
    candles = [
        Candle(
            timestamp=base + i * timedelta(hours=1),
            open=100,
            high=101,
            low=99,
            close=100,
            volume=50,
        )
        for i in range(30)
    ]
    out = relative_volume(candles, period=20)
    # Volumen constante -> volumen actual = promedio -> rvol = 1.
    assert out[-1] == pytest.approx(1.0)
