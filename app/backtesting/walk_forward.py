"""Walk-forward analysis: optimizar y validar avanzando en ventanas moviles.

La trampa que evita: optimizar parametros sobre TODA la historia y quedarte con
"los que mejor anduvieron" garantiza overfitting. El walk-forward optimiza en un
tramo de ENTRENO y mide en el tramo siguiente, OUT-OF-SAMPLE (que no vio). Avanza
asi por toda la serie. El resultado en validacion es la estimacion HONESTA.

El numero que importa: comparar el retorno promedio en ENTRENO (in-sample,
optimizado) vs en VALIDACION (out-of-sample). Si entreno >> validacion, la
optimizacion se sobreajusto. Si se parecen, los parametros generalizan.

Nota honesta sobre el agregado: cada ventana de validacion arranca fresca con el
capital inicial (no compone entre ventanas). Por eso las metricas agregadas de
trades (win rate, profit factor) son una aproximacion razonable, y el titular es
el promedio de retorno por ventana.
"""

from __future__ import annotations

import itertools
from collections.abc import Callable
from dataclasses import dataclass, field

from app.backtesting.engine import BacktestEngine, BacktestResult
from app.backtesting.metrics import BacktestMetrics, compute_metrics
from app.config import Settings
from app.models.candle import Candle
from app.models.trade import Trade
from app.strategies.base import Strategy

# Una "fabrica" arma una estrategia a partir de un diccionario de parametros.
StrategyFactory = Callable[[dict], Strategy]
# El objetivo a maximizar en el entreno (default: retorno).
Objective = Callable[[BacktestResult], float]


@dataclass
class WindowResult:
    """Resultado de una ventana del walk-forward."""

    index: int
    best_params: dict
    train_return: float  # retorno in-sample con los mejores params
    test_return: float  # retorno out-of-sample con esos mismos params
    test_trades: int


@dataclass
class WalkForwardResult:
    """Resultado completo del walk-forward."""

    windows: list[WindowResult] = field(default_factory=list)
    oos_metrics: BacktestMetrics | None = None  # metricas agregadas out-of-sample

    @property
    def avg_train_return(self) -> float:
        return _mean([w.train_return for w in self.windows])

    @property
    def avg_test_return(self) -> float:
        return _mean([w.test_return for w in self.windows])

    @property
    def overfitting_gap(self) -> float:
        """Diferencia entreno - validacion. Grande = la optimizacion overfitteo."""
        return self.avg_train_return - self.avg_test_return


def _mean(xs: list[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def _param_combos(grid: dict[str, list]) -> list[dict]:
    """Producto cartesiano del grid -> lista de diccionarios de parametros."""
    if not grid:
        return [{}]
    keys = list(grid)
    return [dict(zip(keys, vals, strict=True)) for vals in itertools.product(*grid.values())]


def walk_forward(
    settings: Settings,
    factory: StrategyFactory,
    grid: dict[str, list],
    candles: list[Candle],
    symbol: str,
    timeframe: str,
    n_windows: int = 5,
    objective: Objective | None = None,
) -> WalkForwardResult:
    """Corre el walk-forward. Devuelve resultados por ventana + agregado OOS."""
    objective = objective or (lambda r: r.metrics.return_pct)
    combos = _param_combos(grid)
    starting = settings.paper_starting_balance

    n = len(candles)
    block = n // (n_windows + 1)
    if block < 60:
        raise ValueError(
            f"pocas velas ({n}) para {n_windows} ventanas: cada bloque queda en {block}"
        )

    result = WalkForwardResult()
    oos_trades: list[Trade] = []

    for i in range(n_windows):
        train = candles[i * block : (i + 1) * block]
        test = candles[(i + 1) * block : (i + 2) * block]

        # 1. Optimizar: el mejor combo de params en el ENTRENO.
        best_params = combos[0]
        best_score = float("-inf")
        best_train_ret = 0.0
        for params in combos:
            res = BacktestEngine(settings, factory(params)).run(train, symbol, timeframe)
            score = objective(res)
            if score > best_score:
                best_score = score
                best_params = params
                best_train_ret = res.metrics.return_pct

        # 2. Validar: esos params en el tramo de VALIDACION (out-of-sample).
        test_res = BacktestEngine(settings, factory(best_params)).run(test, symbol, timeframe)
        oos_trades.extend(test_res.trades)

        result.windows.append(
            WindowResult(
                index=i,
                best_params=best_params,
                train_return=best_train_ret,
                test_return=test_res.metrics.return_pct,
                test_trades=test_res.metrics.n_trades,
            )
        )

    result.oos_metrics = compute_metrics(oos_trades, starting)
    return result
