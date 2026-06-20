"""Tests de la persistencia de trades."""

import pytest
from sqlalchemy import create_engine, inspect, text

from app.broker.trade_storage import TradeRepository
from app.models.signal import SignalDirection
from app.models.trade import Trade


def _repo() -> TradeRepository:
    return TradeRepository("sqlite:///:memory:")


def _closed() -> Trade:
    t = Trade(
        symbol="BTC/USDT",
        direction=SignalDirection.LONG,
        entry_price=100,
        quantity=2.0,
        stop_loss=95,
        take_profit=110,
        strategy_name="demo",
    )
    t.close(exit_price=110, exit_reason="take_profit", fees=0.5)
    return t


def test_guardar_y_leer_cerrado():
    repo = _repo()
    repo.save(_closed())
    leidos = repo.all_closed()
    assert len(leidos) == 1
    t = leidos[0]
    assert t.symbol == "BTC/USDT"
    assert t.exit_reason == "take_profit"
    assert t.pnl_net == pytest.approx(19.5)  # (110-100)*2 - 0.5 fee


def test_persiste_strategy_name():
    repo = _repo()
    repo.save(_closed())
    assert repo.all_closed()[0].strategy_name == "demo"


def test_persiste_signal_confianza():
    repo = _repo()
    t = _closed()
    t.signal_confianza = 0.85
    repo.save(t)
    assert repo.all_closed()[0].signal_confianza == pytest.approx(0.85)


def test_migracion_agrega_columnas_faltantes(tmp_path):
    # Simulamos una tabla 'trades' VIEJA (esquema reducido, sin columnas nuevas).
    url = f"sqlite:///{tmp_path / 'old.db'}"
    eng = create_engine(url)
    with eng.begin() as conn:
        conn.execute(text("CREATE TABLE trades (id INTEGER PRIMARY KEY, symbol TEXT)"))
    eng.dispose()

    # Instanciar el repo dispara la migracion automatica.
    repo = TradeRepository(url)
    cols = {c["name"] for c in inspect(repo.engine).get_columns("trades")}
    assert "signal_confianza" in cols
    assert "pnl_net" in cols
    assert "strategy_name" in cols
