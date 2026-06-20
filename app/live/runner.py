"""Runner del paper trading en vivo: una iteracion ('tick') del ciclo completo.

Cada tick:
  1. Carga la sesion persistente (capital, posiciones abiertas, contadores).
  2. Baja las velas mas recientes y las valida.
  3. Marca salidas (SL/TP) de las posiciones abiertas con la ultima vela.
  4. Si estamos planos, genera una señal y la pasa por el risk manager.
  5. Segun el modo:
       - auto_open=False (DEFAULT, seguro): solo ALERTA que entraria. No opera.
       - auto_open=True: abre la posicion en paper.
  6. Guarda la sesion.

Esto es el puente hacia la Fase 8 (semi-automatizacion): por defecto el humano
confirma; el bot recomienda y explica, pero no opera solo a menos que se lo pidas.
SIGUE SIENDO PAPER: no hay dinero real en ningun caso.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime

from app.broker.paper_broker import PaperBroker
from app.broker.trade_storage import TradeRepository
from app.config import Settings
from app.data.storage import CandleRepository
from app.data.validation import validate_candles
from app.exchanges.base import MarketDataSource
from app.live.session import LiveSession, PendingSignal
from app.logs.decision_logger import DecisionLogger
from app.logs.setup import get_logger
from app.models.signal import Signal
from app.models.trade import Trade
from app.news.base import EventCalendar
from app.notify.base import Notifier
from app.notify.console import ConsoleNotifier
from app.risk.risk_manager import RiskDecision, RiskManager
from app.strategies.base import Strategy

logger = get_logger("live.runner")


@dataclass
class TickResult:
    """Resultado de una iteracion del loop en vivo."""

    symbol: str
    timeframe: str
    price: float
    signal: Signal
    decision: RiskDecision | None
    closed_trades: list[Trade] = field(default_factory=list)
    opened: Trade | None = None
    equity: float = 0.0
    alerts: list[str] = field(default_factory=list)


class LivePaperRunner:
    """Ejecuta ticks del paper trading en vivo, con estado persistente."""

    def __init__(
        self,
        settings: Settings,
        strategy: Strategy,
        exchange: MarketDataSource,
        candle_repo: CandleRepository,
        trade_repo: TradeRepository,
        session_path: str,
        event_calendar: EventCalendar | None = None,
        audit: DecisionLogger | None = None,
        notifier: Notifier | None = None,
    ) -> None:
        self.s = settings
        self.strategy = strategy
        self.exchange = exchange
        self.candle_repo = candle_repo
        self.trade_repo = trade_repo
        self.session_path = session_path
        self.calendar = event_calendar
        self.audit = audit or DecisionLogger()
        self.notifier = notifier or ConsoleNotifier()

    def tick(self, symbol: str, timeframe: str, auto_open: bool = False) -> TickResult:
        now = datetime.now(UTC)

        # 1. Cargar sesion y reconstruir broker + estado.
        session = LiveSession.load_or_init(self.session_path, self.s.paper_starting_balance)
        state = session.to_risk_state()
        broker = PaperBroker(self.s, state, audit=self.audit)
        broker.open_trades = list(session.open_trades)

        # 2. Bajar velas recientes, validar y guardar.
        candles = self.exchange.fetch_ohlcv(symbol, timeframe, limit=300)
        if not candles:
            raise RuntimeError("el exchange no devolvio velas")
        self.candle_repo.save_candles(symbol, timeframe, candles)
        report = validate_candles(candles, timeframe)
        last = candles[-1]

        alerts: list[str] = []

        # 3. Marcar salidas de posiciones abiertas con la ultima vela (SL/TP).
        cerrados = broker.mark(last, now)
        # 3b. Salida por señal de estrategia (ej. trend que se da vuelta).
        for t in list(broker.open_trades):
            if self.strategy.should_exit(candles, t):
                broker.force_close(t, last.close, "exit_signal", now)
                cerrados.append(t)
        for t in cerrados:
            self.trade_repo.save(t)
            msg = f"CERRADO {t.symbol} por {t.exit_reason}: pnl_net {t.pnl_net:+.2f}"
            alerts.append(msg)
            self.notifier.send("Trade cerrado", msg)

        # 4. Si estamos planos, evaluar señal + riesgo.
        signal = self.strategy.generate(candles, symbol, timeframe)
        decision: RiskDecision | None = None
        opened: Trade | None = None
        # Cada tick recalcula la recomendacion: limpiamos la pendiente anterior.
        session.pending = None

        if not broker.has_open():
            if signal.is_actionable:
                rm = RiskManager(self.s, event_calendar=self.calendar)
                decision = rm.evaluate(signal, state, now, data_is_clean=report.is_clean)
                if decision.approved:
                    if auto_open:
                        opened = broker.open(signal, decision.quantity, now)
                        msg = (
                            f"ABIERTO {signal.direction.value} {symbol} qty {decision.quantity:.6f}"
                        )
                        alerts.append(msg)
                        self.notifier.send("Posicion abierta (auto)", msg)
                    else:
                        # Modo confirmacion manual: guardamos la pendiente y avisamos.
                        session.pending = PendingSignal(
                            signal=signal, quantity=decision.quantity, created_at=now
                        )
                        msg = (
                            f"{signal.direction.value.upper()} {symbol} qty "
                            f"{decision.quantity:.6f} @ {signal.entry_price}. "
                            f"Confirmá con: python -m app.live.cli confirm"
                        )
                        alerts.append(f"SEÑAL PENDIENTE DE CONFIRMACION: {msg}")
                        self.notifier.send("Señal para confirmar", msg)
                else:
                    alerts.append(f"Sin operar: {decision.reasons[0]}")
            else:
                alerts.append("Señal FLAT: la estrategia no propone entrada.")
        else:
            alerts.append(
                f"Posicion abierta en curso ({broker.open_count()}). No se evalua entrada."
            )

        # 5. Guardar sesion.
        session.update_from(state, broker.open_trades)
        session.last_candle_ts = last.timestamp
        session.save(self.session_path)

        self.audit.log_event(
            "live_tick",
            f"Tick {symbol} {timeframe}",
            symbol=symbol,
            price=last.close,
            equity=round(state.equity, 2),
            opened=opened is not None,
            closed=len(cerrados),
            alerts=alerts,
        )

        return TickResult(
            symbol=symbol,
            timeframe=timeframe,
            price=last.close,
            signal=signal,
            decision=decision,
            closed_trades=cerrados,
            opened=opened,
            equity=state.equity,
            alerts=alerts,
        )

    def confirm(self) -> Trade | None:
        """Confirma y ejecuta en paper la señal pendiente (si la hay).

        Es el paso humano de la semi-automatizacion: el bot recomendo, vos confirmas.
        Devuelve el trade abierto, o None si no habia señal pendiente.
        """
        now = datetime.now(UTC)
        session = LiveSession.load_or_init(self.session_path, self.s.paper_starting_balance)
        if session.pending is None:
            logger.info("No hay señal pendiente de confirmacion.")
            return None

        pending = session.pending
        state = session.to_risk_state()
        broker = PaperBroker(self.s, state, audit=self.audit)
        broker.open_trades = list(session.open_trades)

        # Defensa: no abrir si ya hay posicion (la situacion pudo cambiar).
        if broker.has_open():
            logger.warning("Ya hay una posicion abierta; se descarta la pendiente.")
            session.pending = None
            session.save(self.session_path)
            return None

        opened = broker.open(pending.signal, pending.quantity, now)
        session.update_from(state, broker.open_trades)
        session.pending = None
        session.save(self.session_path)

        msg = (
            f"CONFIRMADO {opened.direction.value} {opened.symbol} "
            f"qty {opened.quantity:.6f} @ {opened.entry_price:.2f}"
        )
        self.notifier.send("Posicion abierta (confirmada)", msg)
        self.audit.log_event("confirm", msg, symbol=opened.symbol)
        return opened
