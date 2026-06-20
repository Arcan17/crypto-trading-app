"""Estado del forward test: cuánto lleva corriendo y cómo va vs el backtest.

El forward test es la prueba que el backtest no puede dar: dejar el sistema
operando en paper hacia adelante y medir si la realidad se parece a lo que el
backtest prometio. Este modulo arma ese resumen de forma testeable.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from app.analysis.signal_review import SignalReview, build_signal_review
from app.live.session import LiveSession
from app.models.trade import Trade


@dataclass
class ForwardStatus:
    """Foto del avance del forward paper trading."""

    days_running: float
    starting_balance: float
    equity: float
    return_pct: float
    drawdown: float
    open_positions: int
    closed_trades: int
    review: SignalReview

    def summary(self) -> str:
        return (
            f"{self.days_running:.1f} días | equity {self.equity:.2f} "
            f"({self.return_pct * 100:+.2f}%) | DD {self.drawdown * 100:.1f}% | "
            f"{self.closed_trades} trades cerrados, {self.open_positions} abiertos"
        )


def build_status(
    session: LiveSession,
    closed_trades: list[Trade],
    now: datetime | None = None,
) -> ForwardStatus:
    """Construye el estado del forward test desde la sesion y los trades cerrados."""
    now = now or datetime.now(UTC)
    starting = session.starting_balance or session.equity

    if session.started_at is not None:
        days = (now - session.started_at).total_seconds() / 86400
    else:
        days = 0.0

    drawdown = 0.0
    if session.peak_equity > 0:
        drawdown = max(0.0, (session.peak_equity - session.equity) / session.peak_equity)

    return_pct = (session.equity / starting - 1.0) if starting > 0 else 0.0

    return ForwardStatus(
        days_running=days,
        starting_balance=starting,
        equity=session.equity,
        return_pct=return_pct,
        drawdown=drawdown,
        open_positions=len(session.open_trades),
        closed_trades=len(closed_trades),
        review=build_signal_review(closed_trades),
    )
