"""Reporte de trades cerrados.

Resumen honesto de como fue operando el sistema. Estas son metricas BASICAS
(las completas —drawdown, profit factor, expectancy, sharpe— llegan en Fase 6).

Definiciones:
  - win_rate     : % de trades ganadores. OJO: un win rate alto NO significa
                   rentable si las perdidas son grandes. Hay que mirar el PnL neto.
  - net_pnl      : ganancia total DESPUES de fees. La unica cifra que importa.
  - total_fees   : cuanto te comieron las comisiones (suele sorprender).
"""

from __future__ import annotations

from dataclasses import dataclass

from app.models.trade import Trade


@dataclass
class TradeReport:
    """Resumen de un conjunto de trades cerrados."""

    n_trades: int
    wins: int
    losses: int
    win_rate: float  # 0..1
    gross_pnl: float
    total_fees: float
    total_slippage: float
    net_pnl: float
    avg_win: float
    avg_loss: float

    def summary(self) -> str:
        if self.n_trades == 0:
            return "Sin trades cerrados."
        return (
            f"{self.n_trades} trades | win rate {self.win_rate * 100:.1f}% "
            f"({self.wins}W/{self.losses}L) | "
            f"PnL neto {self.net_pnl:+.2f} | fees {self.total_fees:.2f} | "
            f"slippage {self.total_slippage:.2f}"
        )


def build_report(trades: list[Trade]) -> TradeReport:
    """Construye el reporte a partir de trades CERRADOS (ignora los abiertos)."""
    cerrados = [t for t in trades if t.pnl_net is not None]
    n = len(cerrados)
    if n == 0:
        return TradeReport(0, 0, 0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)

    # Extraemos los PnL netos como floats (ya filtramos los None) para type-safety.
    pnls: list[float] = [t.pnl_net for t in cerrados if t.pnl_net is not None]
    ganancias = [p for p in pnls if p > 0]
    perdidas = [p for p in pnls if p <= 0]

    net_pnl = sum(pnls)
    gross_pnl = sum(g for t in cerrados if (g := t.pnl_gross) is not None)
    total_fees = sum(t.fees_paid for t in cerrados)
    total_slippage = sum(t.slippage_cost for t in cerrados)

    return TradeReport(
        n_trades=n,
        wins=len(ganancias),
        losses=len(perdidas),
        win_rate=len(ganancias) / n,
        gross_pnl=gross_pnl,
        total_fees=total_fees,
        total_slippage=total_slippage,
        net_pnl=net_pnl,
        avg_win=(sum(ganancias) / len(ganancias)) if ganancias else 0.0,
        avg_loss=(sum(perdidas) / len(perdidas)) if perdidas else 0.0,
    )
