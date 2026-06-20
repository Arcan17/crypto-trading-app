"""Estado de riesgo de la cuenta.

El risk manager necesita saber COMO viene el dia para decidir. Este objeto
guarda ese estado: cuanto capital hay, cuanto se gano/perdio hoy, cuantos trades
van, cuando fue el ultimo, y si el kill-switch ya se disparo.

En Fase 5 el paper broker mantendra y actualizara este estado. En Fase 4 lo
usamos para testear las reglas del risk manager de forma aislada.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime


@dataclass
class RiskState:
    """Foto del estado de riesgo de la cuenta en un momento dado."""

    equity: float  # capital actual (incluye PnL realizado)
    peak_equity: float  # maximo equity alcanzado (para calcular drawdown)
    daily_pnl: float = 0.0  # ganancia/perdida realizada en el dia
    trades_today: int = 0  # operaciones abiertas hoy
    last_trade_at: datetime | None = None  # timestamp del ultimo trade
    current_day: date | None = None  # dia al que corresponden los contadores diarios
    kill_switch_triggered: bool = False

    @classmethod
    def initial(cls, starting_balance: float) -> RiskState:
        return cls(equity=starting_balance, peak_equity=starting_balance)

    @property
    def drawdown(self) -> float:
        """Caida actual desde el pico de equity, como fraccion (0.20 = -20%)."""
        if self.peak_equity <= 0:
            return 0.0
        return max(0.0, (self.peak_equity - self.equity) / self.peak_equity)

    def roll_day(self, today: date) -> None:
        """Reinicia los contadores diarios si cambio el dia."""
        if self.current_day != today:
            self.current_day = today
            self.daily_pnl = 0.0
            self.trades_today = 0
