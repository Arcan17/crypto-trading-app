"""Tests del runner de paper trading en vivo (sin red).

Verificamos: que un tick en modo AUTO abre posicion cuando se aprueba, que el
estado PERSISTE entre ticks, y que el modo MANUAL no opera (solo alerta).
"""

from app.broker.trade_storage import TradeRepository
from app.config import Settings
from app.data.storage import CandleRepository
from app.live.runner import LivePaperRunner
from app.live.session import LiveSession
from app.models.candle import Candle
from app.models.signal import Signal, SignalDirection
from app.notify.base import Notifier
from app.strategies.base import Strategy
from tests.conftest import FakeExchange, make_candles


class _RecordingNotifier(Notifier):
    """Notificador de prueba: guarda lo que se envia."""

    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []

    def send(self, title: str, message: str) -> bool:
        self.sent.append((title, message))
        return True


class _AlwaysLong(Strategy):
    name = "always_long"

    def generate(self, candles: list[Candle], symbol: str, timeframe: str) -> Signal:
        close = candles[-1].close
        return Signal(
            symbol=symbol,
            direction=SignalDirection.LONG,
            entry_price=close,
            stop_loss=close - 5,
            take_profit=close + 10,
            confianza=0.9,
            strategy_name=self.name,
        )


def _runner(tmp_path, strategy=None, notifier=None) -> LivePaperRunner:
    settings = Settings(_env_file=None, taker_fee=0.0, slippage_pct=0.0, cooldown_minutes=0)
    return LivePaperRunner(
        settings=settings,
        strategy=strategy or _AlwaysLong(),
        exchange=FakeExchange(make_candles(30)),
        candle_repo=CandleRepository("sqlite:///:memory:"),
        trade_repo=TradeRepository("sqlite:///:memory:"),
        session_path=str(tmp_path / "session.json"),
        notifier=notifier,
    )


def test_tick_auto_abre_posicion(tmp_path):
    runner = _runner(tmp_path)
    res = runner.tick("BTC/USDT", "1h", auto_open=True)
    assert res.opened is not None
    assert res.decision is not None and res.decision.approved


def test_tick_manual_no_opera(tmp_path):
    runner = _runner(tmp_path)
    res = runner.tick("BTC/USDT", "1h", auto_open=False)
    assert res.opened is None
    assert any("pendiente de confirmacion" in a.lower() for a in res.alerts)


def test_estado_persiste_entre_ticks(tmp_path):
    runner = _runner(tmp_path)
    runner.tick("BTC/USDT", "1h", auto_open=True)  # abre 1 posicion

    # La sesion guardada debe tener la posicion abierta.
    session = LiveSession.load_or_init(str(tmp_path / "session.json"), 1000.0)
    assert len(session.open_trades) == 1
    assert session.trades_today == 1

    # Segundo tick: como hay posicion abierta, no evalua nueva entrada.
    res2 = runner.tick("BTC/USDT", "1h", auto_open=True)
    assert res2.opened is None
    assert any("en curso" in a.lower() for a in res2.alerts)


def test_sesion_nueva_arranca_con_capital_inicial(tmp_path):
    session = LiveSession.load_or_init(str(tmp_path / "nueva.json"), 1500.0)
    assert session.equity == 1500.0
    assert session.peak_equity == 1500.0
    assert session.open_trades == []


# --- Flujo de confirmacion manual (Fase 8) --------------------------------


def test_tick_manual_deja_pendiente_y_notifica(tmp_path):
    notifier = _RecordingNotifier()
    runner = _runner(tmp_path, notifier=notifier)
    res = runner.tick("BTC/USDT", "1h", auto_open=False)

    assert res.opened is None
    # Debe quedar una señal pendiente guardada y haberse notificado.
    session = LiveSession.load_or_init(str(tmp_path / "session.json"), 1000.0)
    assert session.pending is not None
    assert session.pending.signal.direction is SignalDirection.LONG
    assert any("confirmar" in t.lower() for t, _ in notifier.sent)


def test_confirm_abre_la_pendiente(tmp_path):
    notifier = _RecordingNotifier()
    runner = _runner(tmp_path, notifier=notifier)
    runner.tick("BTC/USDT", "1h", auto_open=False)  # deja pendiente

    opened = runner.confirm()
    assert opened is not None
    assert opened.direction is SignalDirection.LONG

    # La pendiente se limpio y la posicion quedo abierta en la sesion.
    session = LiveSession.load_or_init(str(tmp_path / "session.json"), 1000.0)
    assert session.pending is None
    assert len(session.open_trades) == 1


def test_confirm_sin_pendiente_devuelve_none(tmp_path):
    runner = _runner(tmp_path)
    assert runner.confirm() is None
