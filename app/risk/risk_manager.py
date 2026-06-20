"""Risk Manager: el guardian que valida cada señal antes de operar.

La estrategia OPINA (genera una señal). El risk manager DECIDE si esa opinion
se puede ejecutar, y con que tamaño. Aplica, en orden, todas las defensas:

  1. Kill-switch activo            -> no operar
  2. Señal FLAT                    -> nada que operar
  3. Datos dudosos                 -> no operar (regla de oro)
  4. Event-risk gate (noticias)    -> no operar cerca de eventos de alto impacto
  5. Perdida diaria maxima         -> no operar mas por hoy
  6. Maximo de trades por dia       -> no operar mas por hoy
  7. Cooldown entre trades          -> esperar
  8. Sizing valido (hay stop, etc.) -> calcular cantidad o rechazar

Devuelve una RiskDecision EXPLICABLE: cada aprobacion o rechazo viene con su
razon, y se audita. Igual que las señales, las decisiones de riesgo se registran.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from app.config import Settings
from app.logs.setup import get_logger
from app.models.signal import Signal
from app.news.base import EventCalendar
from app.risk.kill_switch import check_kill_switch
from app.risk.position_sizing import PositionSize, calculate_position_size
from app.risk.state import RiskState

logger = get_logger("risk.manager")


@dataclass
class RiskDecision:
    """Resultado de evaluar una señal contra todas las reglas de riesgo."""

    approved: bool
    quantity: float = 0.0
    position: PositionSize | None = None
    reasons: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, object]:
        return {
            "approved": self.approved,
            "quantity": round(self.quantity, 8),
            "risk_amount": round(self.position.risk_amount, 2) if self.position else None,
            "notional": round(self.position.notional, 2) if self.position else None,
            "reasons": self.reasons,
        }


class RiskManager:
    """Valida señales contra los limites de riesgo y dimensiona la posicion."""

    def __init__(self, settings: Settings, event_calendar: EventCalendar | None = None) -> None:
        self.s = settings
        self.calendar = event_calendar

    def evaluate(
        self,
        signal: Signal,
        state: RiskState,
        now: datetime,
        data_is_clean: bool = True,
    ) -> RiskDecision:
        """Decide si la señal se puede ejecutar y con que cantidad."""
        # Reiniciar contadores si cambio el dia.
        state.roll_day(now.date())

        # 1. Kill-switch.
        if check_kill_switch(state, self.s.kill_switch_drawdown):
            return self._reject(f"kill-switch activo (drawdown {state.drawdown * 100:.1f}%)")

        # 2. Señal FLAT: no hay nada que operar (no es un error, es disciplina).
        if not signal.is_actionable:
            return self._reject("señal FLAT: la estrategia no propone entrada")

        # 3. Datos dudosos -> no operar.
        if not data_is_clean:
            return self._reject("datos de mercado no confiables (reporte de calidad sucio)")

        # 4. Event-risk gate (noticias de alto impacto).
        evento = self._blocking_event(now)
        if evento is not None:
            return self._reject(
                f"event-risk gate: evento de alto impacto cerca "
                f"('{evento.name}' @ {evento.timestamp.isoformat()})"
            )

        # 5. Perdida diaria maxima (en $ relativo al equity actual).
        limite_perdida = self.s.max_daily_loss * state.equity
        if state.daily_pnl <= -limite_perdida:
            return self._reject(
                f"perdida diaria maxima alcanzada "
                f"({state.daily_pnl:.2f} <= -{limite_perdida:.2f})"
            )

        # 6. Maximo de trades por dia.
        if state.trades_today >= self.s.max_trades_per_day:
            return self._reject(
                f"maximo de trades diarios alcanzado "
                f"({state.trades_today}/{self.s.max_trades_per_day})"
            )

        # 7. Cooldown entre trades.
        if state.last_trade_at is not None:
            transcurrido = now - state.last_trade_at
            cooldown = timedelta(minutes=self.s.cooldown_minutes)
            if transcurrido < cooldown:
                faltan = cooldown - transcurrido
                return self._reject(
                    f"cooldown activo: faltan {faltan.total_seconds() / 60:.1f} min"
                )

        # 8. Sizing: necesitamos stop_loss y entry validos.
        if signal.entry_price is None or signal.stop_loss is None:
            return self._reject("señal sin entry/stop_loss: no se puede dimensionar")

        try:
            position = calculate_position_size(
                equity=state.equity,
                risk_per_trade=self.s.risk_per_trade,
                entry_price=signal.entry_price,
                stop_loss=signal.stop_loss,
                max_position_pct=self.s.max_position_pct,
            )
        except ValueError as exc:
            return self._reject(f"sizing invalido: {exc}")

        if position.quantity <= 0:
            return self._reject("cantidad calculada <= 0")

        razones = [
            f"riesgo {self.s.risk_per_trade * 100:.1f}% de {state.equity:.2f} "
            f"= {position.risk_amount:.2f}",
            f"cantidad {position.quantity:.6f} (notional {position.notional:.2f})",
        ]
        if position.capped_by_equity:
            razones.append("posicion recortada por tope de equity (sin leverage)")

        logger.info("Señal APROBADA: %s", "; ".join(razones))
        return RiskDecision(
            approved=True,
            quantity=position.quantity,
            position=position,
            reasons=razones,
        )

    def _blocking_event(self, now: datetime):
        """Devuelve el evento de alto impacto que bloquea, si lo hay."""
        if self.calendar is None or self.s.event_block_minutes <= 0:
            return None
        ventana = timedelta(minutes=self.s.event_block_minutes)
        cercanos = self.calendar.high_impact_near(now, ventana)
        return cercanos[0] if cercanos else None

    def _reject(self, motivo: str) -> RiskDecision:
        logger.info("Señal RECHAZADA: %s", motivo)
        return RiskDecision(approved=False, reasons=[motivo])
