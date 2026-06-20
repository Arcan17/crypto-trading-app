"""Motor de backtest: recorre la historia SIN mirar el futuro.

Orden del loop (la clave para no hacer trampa):
  Para cada vela i:
    1. PRIMERO marcar salidas de posiciones abiertas con la vela i
       (solo si la posicion se abrio en una vela ANTERIOR).
    2. DESPUES, si estamos planos, generar señal con velas [0..i] y, si el risk
       manager aprueba, abrir al CIERRE de la vela i.
  Resultado: una posicion abierta en i recien se evalua con la vela i+1.
  Nunca usamos datos de una vela para decidir algo que ocurre en esa misma vela.

Simplificaciones (honestas, a mejorar despues):
  - Una sola posicion a la vez.
  - Entrada al cierre de la vela de señal (el slippage de Fase 5 compensa en parte).
  - Recalcula indicadores desde cero en cada vela: O(n^2), suficiente para historiales
    chicos; se puede optimizar con calculo incremental si hace falta.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.backtesting.metrics import (
    BacktestMetrics,
    compute_metrics,
    equity_curve,
    max_drawdown,
)
from app.broker.paper_broker import PaperBroker
from app.config import Settings
from app.logs.decision_logger import DecisionLogger
from app.logs.setup import get_logger
from app.models.candle import Candle
from app.models.trade import Trade
from app.news.base import EventCalendar
from app.risk.risk_manager import RiskManager
from app.risk.state import RiskState
from app.strategies.base import Strategy

logger = get_logger("backtest.engine")


class _NullAudit(DecisionLogger):
    """Auditoria que no escribe nada: evita ensuciar el log real en backtests."""

    def __init__(self) -> None:  # no toca el filesystem
        pass

    def log_event(self, *args, **kwargs) -> None:
        pass

    def log_signal(self, *args, **kwargs) -> None:
        pass


@dataclass
class BacktestResult:
    """Resultado completo de un backtest."""

    trades: list[Trade]
    metrics: BacktestMetrics
    equity_curve: list[float]
    starting_balance: float
    final_equity: float
    candles_processed: int
    buy_hold_return_pct: float = 0.0  # benchmark: comprar y aguantar todo el periodo
    buy_hold_max_drawdown: float = 0.0  # peor caida de comprar y aguantar

    @property
    def beats_buy_hold(self) -> bool:
        """True si la estrategia supero el simple buy & hold (en retorno crudo)."""
        return self.metrics.return_pct > self.buy_hold_return_pct

    @property
    def calmar(self) -> float:
        """Retorno por unidad de drawdown de la ESTRATEGIA (retorno / maxDD).

        Mide cuanto ganas por cada unidad de "dolor" (caida) que soportas. Es la
        forma justa de comparar sistemas con perfiles de riesgo distintos.
        """
        return (
            self.metrics.return_pct / self.metrics.max_drawdown
            if self.metrics.max_drawdown > 0
            else 0.0
        )

    @property
    def buy_hold_calmar(self) -> float:
        """Retorno por unidad de drawdown del buy & hold."""
        return (
            self.buy_hold_return_pct / self.buy_hold_max_drawdown
            if self.buy_hold_max_drawdown > 0
            else 0.0
        )

    @property
    def beats_buy_hold_risk_adjusted(self) -> bool:
        """True si, AJUSTADO POR RIESGO (Calmar), la estrategia supera al buy & hold."""
        return self.calmar > self.buy_hold_calmar


class BacktestEngine:
    """Corre una estrategia sobre una serie historica y mide su desempeño."""

    def __init__(
        self,
        settings: Settings,
        strategy: Strategy,
        event_calendar: EventCalendar | None = None,
    ) -> None:
        self.settings = settings
        self.strategy = strategy
        # Por defecto SIN calendario: las fechas de ejemplo no deben afectar el backtest.
        # Para medir el efecto del event-gate, pasar un calendario historico real.
        self.event_calendar = event_calendar

    def run(self, candles: list[Candle], symbol: str, timeframe: str) -> BacktestResult:
        starting = self.settings.paper_starting_balance
        state = RiskState.initial(starting)
        broker = PaperBroker(self.settings, state, audit=_NullAudit())
        rm = RiskManager(self.settings, event_calendar=self.event_calendar)

        entry_index = -1
        n = len(candles)

        for i, candle in enumerate(candles):
            # 1. Marcar salidas con esta vela (solo si la posicion es de una vela previa).
            if broker.has_open() and i > entry_index:
                broker.mark(candle, candle.timestamp)

            # 1b. Salida por SEÑAL de estrategia (ej. trend following que se da vuelta).
            #     Se evalua solo si sigue abierta tras el SL/TP, con datos hasta i (sin lookahead).
            if broker.has_open() and i > entry_index:
                for t in list(broker.open_trades):
                    if self.strategy.should_exit(candles[: i + 1], t):
                        broker.force_close(t, candle.close, "exit_signal", candle.timestamp)

            # 2. Si estamos planos, evaluar una nueva entrada con datos hasta i.
            if not broker.has_open() and i < n - 1:
                signal = self.strategy.generate(candles[: i + 1], symbol, timeframe)
                if signal.is_actionable:
                    decision = rm.evaluate(signal, state, candle.timestamp, data_is_clean=True)
                    if decision.approved:
                        broker.open(signal, decision.quantity, candle.timestamp)
                        entry_index = i

        # Cerrar cualquier posicion abierta al final, para contabilidad completa.
        if broker.has_open():
            last = candles[-1]
            for t in list(broker.open_trades):
                broker.force_close(t, last.close, "end_of_data", last.timestamp)

        trades = broker.closed_trades
        metrics = compute_metrics(trades, starting)
        curve = equity_curve(trades, starting)

        # Benchmark: comprar la primera vela y aguantar hasta la ultima.
        buy_hold = (candles[-1].close / candles[0].close - 1.0) if candles else 0.0
        # Drawdown del buy & hold: la curva de precios normalizada al capital inicial.
        bh_curve = (
            [starting * (c.close / candles[0].close) for c in candles] if candles else [starting]
        )
        bh_dd, _ = max_drawdown(bh_curve)

        logger.info("Backtest %s %s: %s", symbol, timeframe, metrics.summary())
        return BacktestResult(
            trades=trades,
            metrics=metrics,
            equity_curve=curve,
            starting_balance=starting,
            final_equity=state.equity,
            candles_processed=n,
            buy_hold_return_pct=buy_hold,
            buy_hold_max_drawdown=bh_dd,
        )
