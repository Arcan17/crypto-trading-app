"""Tests del validador de calidad de datos.

Construimos series donde SABEMOS exactamente que problema hay, y verificamos
que el validador lo detecta. Si estos tests fallan, no podemos confiar en
ningun dato que entre a la app.
"""

from app.data.validation import validate_candles
from app.models.candle import Candle
from tests.conftest import make_candles


def test_serie_limpia_es_clean():
    report = validate_candles(make_candles(20), "1h")
    assert report.is_clean
    assert report.total == 20


def test_detecta_gap():
    candles = make_candles(5)  # velas horarias 00,01,02,03,04
    # Borramos la del medio (indice 2) -> queda un hueco de 2h entre 01 y 03
    del candles[2]
    report = validate_candles(candles, "1h")
    assert not report.is_clean
    assert len(report.gaps) == 1
    assert report.missing_candles == 1


def test_detecta_duplicado():
    candles = make_candles(5)
    candles.insert(3, candles[2])  # repetimos una vela
    report = validate_candles(candles, "1h")
    assert len(report.duplicates) == 1


def test_detecta_desorden():
    candles = make_candles(5)
    candles[1], candles[3] = candles[3], candles[1]  # desordenamos
    report = validate_candles(candles, "1h")
    assert report.out_of_order is True


def test_detecta_volumen_cero():
    candles = make_candles(3)
    candles[1] = Candle(
        timestamp=candles[1].timestamp,
        open=100,
        high=101,
        low=99,
        close=100,
        volume=0.0,
    )
    report = validate_candles(candles, "1h")
    assert any("volumen cero" in a for a in report.anomalies)


def test_detecta_rango_extremo():
    candles = make_candles(3)
    ts = candles[1].timestamp
    # Vela que se mueve 50% (high/low - 1 = 0.5) -> anomalia
    candles[1] = Candle(timestamp=ts, open=100, high=150, low=100, close=120, volume=10)
    report = validate_candles(candles, "1h")
    assert any("rango intra-vela" in a for a in report.anomalies)


def test_serie_vacia():
    report = validate_candles([], "1h")
    assert not report.is_clean
    assert report.total == 0


def test_timeframe_desconocido():
    report = validate_candles(make_candles(3), "7h")
    assert not report.is_clean
    assert any("timeframe desconocido" in a for a in report.anomalies)
