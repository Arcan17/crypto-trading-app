"""Metricas de backtest: el veredicto honesto sobre una estrategia.

Ninguna metrica sola alcanza. Hay que leerlas juntas:
  - Una estrategia con 90% win rate puede perder plata si las pocas perdidas
    son enormes (profit factor < 1).
  - Una con 40% win rate puede ser excelente si gana mucho cuando acierta.
  - Un retorno alto con un drawdown del 60% es injugable: nadie aguanta ver
    su cuenta caer a la mitad sin apagar el bot.

Por eso reportamos todo el panel, no un solo numero.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from app.models.trade import Trade


@dataclass
class BacktestMetrics:
    """Panel completo de metricas de un backtest."""

    n_trades: int
    wins: int
    losses: int
    win_rate: float  # 0..1
    gross_pnl: float
    total_fees: float
    net_pnl: float
    return_pct: float  # net_pnl / capital_inicial
    profit_factor: float  # suma ganancias / |suma perdidas|
    expectancy: float  # PnL neto promedio por trade ($)
    max_drawdown: float  # fraccion (0.25 = -25%)
    max_drawdown_abs: float  # en $
    sharpe: float  # aproximado, sobre retornos por trade (NO anualizado)
    max_losing_streak: int  # racha mas larga de perdidas consecutivas

    def summary(self) -> str:
        if self.n_trades == 0:
            return "Sin trades: la estrategia no operó en este periodo."
        return (
            f"{self.n_trades} trades | win {self.win_rate * 100:.1f}% | "
            f"PnL {self.net_pnl:+.2f} ({self.return_pct * 100:+.2f}%) | "
            f"PF {self.profit_factor:.2f} | exp {self.expectancy:+.2f}/trade | "
            f"maxDD {self.max_drawdown * 100:.1f}% | "
            f"racha- {self.max_losing_streak} | Sharpe~ {self.sharpe:.2f}"
        )


def equity_curve(trades: list[Trade], starting_balance: float) -> list[float]:
    """Curva de equity trade a trade: capital inicial + PnL neto acumulado."""
    curve = [starting_balance]
    equity = starting_balance
    for t in trades:
        if t.pnl_net is not None:
            equity += t.pnl_net
            curve.append(equity)
    return curve


def max_drawdown(curve: list[float]) -> tuple[float, float]:
    """Maximo drawdown de una curva de equity. Devuelve (fraccion, absoluto $)."""
    peak = curve[0]
    max_dd_frac = 0.0
    max_dd_abs = 0.0
    for v in curve:
        peak = max(peak, v)
        caida_abs = peak - v
        caida_frac = caida_abs / peak if peak > 0 else 0.0
        if caida_frac > max_dd_frac:
            max_dd_frac = caida_frac
            max_dd_abs = caida_abs
    return max_dd_frac, max_dd_abs


def _max_losing_streak(trades: list[Trade]) -> int:
    """Racha mas larga de perdidas consecutivas (en orden de cierre)."""
    racha = 0
    peor = 0
    for t in trades:
        if t.pnl_net is not None and t.pnl_net <= 0:
            racha += 1
            peor = max(peor, racha)
        else:
            racha = 0
    return peor


def _sharpe(trades: list[Trade], starting_balance: float) -> float:
    """Sharpe aproximado sobre retornos por trade (no anualizado).

    Retorno de cada trade como fraccion del capital inicial; Sharpe = media/desvio.
    Es un proxy de "cuanta ganancia por unidad de variabilidad". 0 si no hay varianza.
    """
    rets = [p / starting_balance for t in trades if (p := t.pnl_net) is not None]
    if len(rets) < 2:
        return 0.0
    media = sum(rets) / len(rets)
    var = sum((r - media) ** 2 for r in rets) / (len(rets) - 1)
    desvio = math.sqrt(var)
    return media / desvio if desvio > 0 else 0.0


def compute_metrics(trades: list[Trade], starting_balance: float) -> BacktestMetrics:
    """Calcula el panel completo a partir de trades cerrados."""
    cerrados = [t for t in trades if t.pnl_net is not None]
    n = len(cerrados)
    if n == 0:
        return BacktestMetrics(0, 0, 0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0)

    pnls: list[float] = [t.pnl_net for t in cerrados if t.pnl_net is not None]
    ganancias = [p for p in pnls if p > 0]
    perdidas = [p for p in pnls if p <= 0]
    net_pnl = sum(pnls)
    suma_perdidas = abs(sum(perdidas))

    if suma_perdidas == 0:
        profit_factor = math.inf if ganancias else 0.0
    else:
        profit_factor = sum(ganancias) / suma_perdidas

    curve = equity_curve(cerrados, starting_balance)
    dd_frac, dd_abs = max_drawdown(curve)

    return BacktestMetrics(
        n_trades=n,
        wins=len(ganancias),
        losses=len(perdidas),
        win_rate=len(ganancias) / n,
        gross_pnl=sum(g for t in cerrados if (g := t.pnl_gross) is not None),
        total_fees=sum(t.fees_paid for t in cerrados),
        net_pnl=net_pnl,
        return_pct=net_pnl / starting_balance if starting_balance > 0 else 0.0,
        profit_factor=profit_factor,
        expectancy=net_pnl / n,
        max_drawdown=dd_frac,
        max_drawdown_abs=dd_abs,
        sharpe=_sharpe(cerrados, starting_balance),
        max_losing_streak=_max_losing_streak(cerrados),
    )
