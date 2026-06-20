"""Tests del orquestador MarketDataService (sin red, con FakeExchange).

Verificamos que el flujo completo funciona: bajar -> validar -> guardar,
y que el reporte de calidad refleja el estado real de los datos.
"""

import pytest

from app.data.market_data import MarketDataService
from app.data.storage import CandleRepository
from app.logs.decision_logger import DecisionLogger
from tests.conftest import FakeExchange, make_candles


def _service(candles=None, tmp_audit=None) -> MarketDataService:
    return MarketDataService(
        exchange=FakeExchange(candles),
        repository=CandleRepository("sqlite:///:memory:"),
        audit=tmp_audit,
    )


def test_update_guarda_y_reporta(tmp_path):
    audit = DecisionLogger(tmp_path / "decisions.jsonl")
    service = _service(make_candles(12), audit)
    report = service.update_ohlcv("BTC/USDT", "1h", limit=12)

    assert report.is_clean
    assert report.symbol == "BTC/USDT"
    assert len(service.get_stored("BTC/USDT", "1h")) == 12


def test_update_detecta_datos_sucios(tmp_path):
    candles = make_candles(6)
    del candles[2]  # creamos un gap
    audit = DecisionLogger(tmp_path / "decisions.jsonl")
    service = _service(candles, audit)
    report = service.update_ohlcv("BTC/USDT", "1h")

    assert not report.is_clean
    assert len(report.gaps) == 1
    # Aun con datos sucios, se guardan (queremos el dato crudo)
    assert len(service.get_stored("BTC/USDT", "1h")) == len(candles)


def test_auditoria_registra_data_quality(tmp_path):
    audit = DecisionLogger(tmp_path / "decisions.jsonl")
    service = _service(make_candles(5), audit)
    service.update_ohlcv("BTC/USDT", "1h")

    registros = audit.read_all()
    assert any(r["type"] == "data_quality" for r in registros)


def test_ticker_calcula_spread(tmp_path):
    audit = DecisionLogger(tmp_path / "decisions.jsonl")
    service = _service(tmp_audit=audit)
    ticker = service.current_ticker("BTC/USDT")
    # bid=99.9 ask=100.1 -> spread=0.2, mid=100 -> 0.2%
    # Nunca comparar floats con ==: 100.1-99.9 no da exactamente 0.2 en binario.
    assert ticker.spread == pytest.approx(0.2)
    assert ticker.spread_pct == pytest.approx(0.2)
