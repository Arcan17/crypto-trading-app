"""Estado persistente de una sesion de paper trading en vivo.

El loop en vivo corre una iteracion ('tick') por vez (por ejemplo, una por hora
disparada por cron). Entre ticks, el estado tiene que SOBREVIVIR: cuanto capital
hay, que posiciones siguen abiertas, los contadores del dia. Lo guardamos en un
archivo JSON legible.

Asi la sesion es reanudable: podes apagar la maquina y al volver el bot sabe
exactamente donde quedo.
"""

from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path

from pydantic import BaseModel, Field

from app.models.signal import Signal
from app.models.trade import Trade
from app.risk.state import RiskState


class PendingSignal(BaseModel):
    """Una señal aprobada por el riesgo que ESPERA confirmacion manual.

    El bot recomendo entrar; el humano todavia no dijo que si. Guardamos la
    señal y la cantidad para poder ejecutarla tal cual si se confirma.
    """

    signal: Signal
    quantity: float
    created_at: datetime


class LiveSession(BaseModel):
    """Estado serializable de una sesion de paper en vivo."""

    equity: float
    peak_equity: float
    daily_pnl: float = 0.0
    trades_today: int = 0
    last_trade_at: datetime | None = None
    current_day: date | None = None
    kill_switch_triggered: bool = False
    open_trades: list[Trade] = Field(default_factory=list)
    last_candle_ts: datetime | None = None
    pending: PendingSignal | None = None
    started_at: datetime | None = None  # cuando arrancó el forward test
    starting_balance: float | None = None  # capital con el que arrancó (para el retorno)

    @classmethod
    def load_or_init(cls, path: str | Path, starting_balance: float) -> LiveSession:
        """Carga la sesion del archivo, o crea una nueva si no existe."""
        p = Path(path)
        if p.exists():
            return cls.model_validate_json(p.read_text(encoding="utf-8"))
        from datetime import UTC

        return cls(
            equity=starting_balance,
            peak_equity=starting_balance,
            starting_balance=starting_balance,
            started_at=datetime.now(UTC),
        )

    def save(self, path: str | Path) -> None:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(self.model_dump_json(indent=2), encoding="utf-8")

    def to_risk_state(self) -> RiskState:
        """Reconstruye el RiskState que usan el broker y el risk manager."""
        return RiskState(
            equity=self.equity,
            peak_equity=self.peak_equity,
            daily_pnl=self.daily_pnl,
            trades_today=self.trades_today,
            last_trade_at=self.last_trade_at,
            current_day=self.current_day,
            kill_switch_triggered=self.kill_switch_triggered,
        )

    def update_from(self, state: RiskState, open_trades: list[Trade]) -> None:
        """Vuelca el estado en vivo de vuelta a la sesion (antes de guardar)."""
        self.equity = state.equity
        self.peak_equity = state.peak_equity
        self.daily_pnl = state.daily_pnl
        self.trades_today = state.trades_today
        self.last_trade_at = state.last_trade_at
        self.current_day = state.current_day
        self.kill_switch_triggered = state.kill_switch_triggered
        self.open_trades = open_trades

    def to_readable(self) -> dict:
        """Resumen legible (para mostrar o loggear)."""
        return json.loads(self.model_dump_json())
