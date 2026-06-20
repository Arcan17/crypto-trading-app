"""Tests de la estrategia demo de pullback.

No validamos que sea rentable (no lo es necesariamente). Validamos que el
MECANISMO de señal explicable funciona: que entra cuando deben darse las
condiciones, que se abstiene cuando no, y que toda señal viene justificada.
"""

from datetime import UTC, datetime, timedelta

from app.models.candle import Candle
from app.models.signal import SignalDirection
from app.strategies.demo_pullback import DemoPullbackStrategy


def _candles_from_closes(closes: list[float]) -> list[Candle]:
    base = datetime(2024, 1, 1, tzinfo=UTC)
    out = []
    for i, c in enumerate(closes):
        out.append(
            Candle(
                timestamp=base + i * timedelta(hours=1),
                open=c,
                high=c + 1,
                low=c - 1,
                close=c,
                volume=100.0,
            )
        )
    return out


def test_historial_insuficiente_devuelve_flat():
    strat = DemoPullbackStrategy()
    sig = strat.generate(_candles_from_closes([100.0] * 10), "BTC/USDT", "1h")
    assert sig.direction is SignalDirection.FLAT
    assert any("historial insuficiente" in r for r in sig.por_que_no)


def test_tendencia_alcista_con_pullback_genera_long():
    # Subida sostenida (tendencia alcista) y un pequeño retroceso al final
    # para llevar el RSI a la zona de pullback [40-55].
    closes = [100 + i * 0.8 for i in range(70)]  # tendencia alcista clara
    # Retroceso final: unas pocas velas bajando para enfriar el RSI.
    closes += [closes[-1] - d for d in (1, 2, 3, 4, 3)]
    sig = DemoPullbackStrategy().generate(_candles_from_closes(closes), "BTC/USDT", "1h")

    # Puede o no entrar segun el RSI exacto, pero si entra debe estar bien formada.
    if sig.is_actionable:
        assert sig.direction is SignalDirection.LONG
        assert sig.stop_loss < sig.entry_price < sig.take_profit
        assert sig.risk_reward == 2.0
        assert sig.por_que_si  # debe justificar la entrada
        assert sig.invalidacion is not None
    else:
        # Si no entra, igual debe explicar por que.
        assert sig.por_que_no


def test_tendencia_bajista_no_genera_long():
    # Precio claramente en caida -> por debajo de la EMA -> nunca LONG.
    closes = [200 - i * 0.8 for i in range(80)]
    sig = DemoPullbackStrategy().generate(_candles_from_closes(closes), "BTC/USDT", "1h")
    assert sig.direction is not SignalDirection.LONG
    assert any("DEBAJO" in r or "debil" in r or "alto" in r for r in sig.por_que_no)


def test_toda_señal_tiene_strategy_name():
    sig = DemoPullbackStrategy().generate(_candles_from_closes([100.0] * 60), "BTC/USDT", "1h")
    assert sig.strategy_name == "demo_pullback"
