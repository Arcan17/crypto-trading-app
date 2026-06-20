"""Tests de la estrategia mean-reversion."""

from datetime import UTC, datetime, timedelta

from app.models.candle import Candle
from app.models.signal import SignalDirection
from app.strategies.mean_reversion import MeanReversionStrategy


def _candles(closes: list[float]) -> list[Candle]:
    base = datetime(2024, 1, 1, tzinfo=UTC)
    return [
        Candle(
            timestamp=base + i * timedelta(hours=1),
            open=c,
            high=c + 1,
            low=c - 1,
            close=c,
            volume=100.0,
        )
        for i, c in enumerate(closes)
    ]


def test_historial_insuficiente_flat():
    sig = MeanReversionStrategy().generate(_candles([100.0] * 5), "BTC/USDT", "1h")
    assert sig.direction is SignalDirection.FLAT


def test_sobreventa_bajo_media_genera_long():
    # Precio estable y luego una caida fuerte -> RSI sobreventa + bajo la media.
    closes = [100.0] * 25 + [98, 95, 92, 89, 86, 83]
    sig = MeanReversionStrategy().generate(_candles(closes), "BTC/USDT", "1h")
    assert sig.direction is SignalDirection.LONG
    assert sig.stop_loss < sig.entry_price < sig.take_profit  # TP = la media, por encima
    assert sig.por_que_si


def test_precio_sobre_media_no_opera():
    # Subida sostenida -> RSI alto, precio sobre la media -> no hay entrada.
    closes = [100 + i for i in range(40)]
    sig = MeanReversionStrategy().generate(_candles(closes), "BTC/USDT", "1h")
    assert sig.direction is SignalDirection.FLAT
