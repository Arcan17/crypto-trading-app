"""Tests del almacenamiento SQLite.

Usamos una base en memoria (sqlite:///:memory: -> se borra al terminar).
Lo critico que probamos: la IDEMPOTENCIA. Guardar las mismas velas dos veces
no debe duplicar nada.
"""

from app.data.storage import CandleRepository
from tests.conftest import make_candles


def _repo() -> CandleRepository:
    return CandleRepository("sqlite:///:memory:")


def test_guardar_y_leer():
    repo = _repo()
    candles = make_candles(10)
    nuevas = repo.save_candles("BTC/USDT", "1h", candles)
    assert nuevas == 10
    leidas = repo.get_candles("BTC/USDT", "1h")
    assert len(leidas) == 10
    # El orden debe ser cronologico ascendente
    assert leidas[0].timestamp < leidas[-1].timestamp


def test_idempotencia():
    repo = _repo()
    candles = make_candles(10)
    repo.save_candles("BTC/USDT", "1h", candles)
    # Guardamos las MISMAS velas otra vez
    nuevas = repo.save_candles("BTC/USDT", "1h", candles)
    assert nuevas == 0
    assert repo.count("BTC/USDT", "1h") == 10


def test_solape_parcial():
    repo = _repo()
    repo.save_candles("BTC/USDT", "1h", make_candles(10))
    # 15 velas: las primeras 10 ya existen, 5 son nuevas
    nuevas = repo.save_candles("BTC/USDT", "1h", make_candles(15))
    assert nuevas == 5
    assert repo.count("BTC/USDT", "1h") == 15


def test_simbolos_separados():
    repo = _repo()
    repo.save_candles("BTC/USDT", "1h", make_candles(10))
    repo.save_candles("ETH/USDT", "1h", make_candles(7))
    assert repo.count("BTC/USDT", "1h") == 10
    assert repo.count("ETH/USDT", "1h") == 7


def test_limit_devuelve_las_mas_recientes():
    repo = _repo()
    repo.save_candles("BTC/USDT", "1h", make_candles(20))
    ultimas = repo.get_candles("BTC/USDT", "1h", limit=5)
    assert len(ultimas) == 5
    # Deben ser las 5 mas recientes, en orden ascendente
    todas = repo.get_candles("BTC/USDT", "1h")
    assert ultimas[-1].timestamp == todas[-1].timestamp
