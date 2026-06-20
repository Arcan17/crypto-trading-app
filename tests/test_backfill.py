"""Tests del backfill paginado (sin red).

Usamos un exchange falso con un historial finito que respeta `since` y `limit`,
para verificar que el paginado recorre TODO el historial en varios lotes.
"""

from datetime import UTC, datetime, timedelta

from app.data.market_data import MarketDataService
from app.data.storage import CandleRepository
from app.data.validation import timeframe_to_ms
from app.exchanges.base import MarketDataSource
from app.logs.decision_logger import DecisionLogger
from app.models.candle import Candle
from app.models.ticker import Ticker


class PaginatingFakeExchange(MarketDataSource):
    """Exchange falso: devuelve, desde `since`, hasta `limit` velas de su historial."""

    def __init__(self, history: list[Candle]) -> None:
        self._history = sorted(history, key=lambda c: c.timestamp)

    @property
    def name(self) -> str:
        return "fake_paginating"

    def fetch_ohlcv(self, symbol, timeframe, limit=500, since=None) -> list[Candle]:
        items = self._history
        if since is not None:
            since_dt = datetime.fromtimestamp(since / 1000, tz=UTC)
            items = [c for c in items if c.timestamp >= since_dt]
        return items[:limit]

    def fetch_ticker(self, symbol) -> Ticker:
        raise NotImplementedError


def _make_history(n: int, timeframe: str = "1h") -> list[Candle]:
    """Genera n velas horarias terminando en la hora actual (alineadas a now)."""
    step = timedelta(milliseconds=timeframe_to_ms(timeframe))
    now = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    start = now - (n - 1) * step
    out = []
    for i in range(n):
        price = 100 + i
        out.append(
            Candle(
                timestamp=start + i * step,
                open=price,
                high=price + 1,
                low=price - 1,
                close=price,
                volume=10.0,
            )
        )
    return out


def _service(history, tmp_path):
    return MarketDataService(
        exchange=PaginatingFakeExchange(history),
        repository=CandleRepository("sqlite:///:memory:"),
        audit=DecisionLogger(tmp_path / "decisions.jsonl"),
    )


def test_backfill_pagina_en_varios_lotes(tmp_path):
    # 2500 velas con lotes de 1000 -> requiere 3 pedidos.
    history = _make_history(2500)
    service = _service(history, tmp_path)
    service.backfill("BTC/USDT", "1h", total_candles=2500, batch_limit=1000)
    # Debe haber recuperado y guardado todo el historial.
    assert service.repo.count("BTC/USDT", "1h") == 2500


def test_backfill_idempotente(tmp_path):
    history = _make_history(1500)
    service = _service(history, tmp_path)
    service.backfill("BTC/USDT", "1h", total_candles=1500, batch_limit=1000)
    # Correr de nuevo no agrega duplicados.
    nuevas = service.backfill("BTC/USDT", "1h", total_candles=1500, batch_limit=1000)
    assert nuevas == 0
    assert service.repo.count("BTC/USDT", "1h") == 1500
