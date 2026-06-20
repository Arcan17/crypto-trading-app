"""CLI de backtest: corre una estrategia sobre la historia guardada y mide su edge.

    python -m app.backtesting.cli --symbol BTC/USDT --timeframe 1h --train 0.7

Hace tres cosas:
  1. Backtest sobre TODA la historia disponible.
  2. Split train/test cronologico.
  3. Backtest en train y en test por separado, para detectar overfitting:
     si el resultado en test es MUCHO peor que en train, la estrategia no
     generaliza (se sobreajusto al pasado).
"""

from __future__ import annotations

import argparse
from datetime import date

from app.backtesting.engine import BacktestEngine, BacktestResult
from app.backtesting.split import slice_by_date, split_candles
from app.config import get_settings
from app.data.storage import CandleRepository
from app.logs.setup import setup_logging
from app.strategies.demo_pullback import DemoPullbackStrategy
from app.strategies.mean_reversion import MeanReversionStrategy
from app.strategies.regime_router import RegimeRouter
from app.strategies.trend_following import DonchianTrendStrategy

STRATEGIES = {
    "demo": DemoPullbackStrategy,
    "trend": DonchianTrendStrategy,
    "range": MeanReversionStrategy,
    "regime": RegimeRouter,
}


def _print_result(titulo: str, res: BacktestResult) -> None:
    print(f"\n=== {titulo} ===")
    print(f"  Velas procesadas: {res.candles_processed}")
    print(f"  {res.metrics.summary()}")
    if res.metrics.n_trades > 0:
        print(f"  Capital: {res.starting_balance:.0f} -> {res.final_equity:.2f}")
        print(f"  Fees totales: {res.metrics.total_fees:.2f}")
    # Benchmark honesto: ¿le gano a comprar y aguantar?
    veredicto = "SUPERA" if res.beats_buy_hold else "NO supera"
    print(
        f"  vs B&H (retorno crudo): {res.metrics.return_pct * 100:+.2f}% vs "
        f"{res.buy_hold_return_pct * 100:+.2f}%  ->  {veredicto}"
    )
    # Comparacion JUSTA: retorno por unidad de drawdown (Calmar).
    # OJO: el Calmar solo tiene sentido con retornos POSITIVOS (ratio sobre una
    # caida). Si hay retornos negativos, manda la comparacion de retorno crudo.
    if res.metrics.return_pct > 0 and res.buy_hold_return_pct > 0:
        veredicto_r = "SUPERA" if res.beats_buy_hold_risk_adjusted else "NO supera"
        print(
            f"  vs B&H (ajustado por riesgo, Calmar): {res.calmar:.2f} vs "
            f"{res.buy_hold_calmar:.2f}  ->  {veredicto_r}"
        )
    else:
        print("  (Calmar no aplica: hay retornos negativos; ver retorno crudo y drawdown)")
    print(
        f"  Drawdown maximo: estrategia {res.metrics.max_drawdown * 100:.1f}% | "
        f"B&H {res.buy_hold_max_drawdown * 100:.1f}%"
    )


def main() -> None:
    settings = get_settings()
    setup_logging(settings, quiet_console=True)

    parser = argparse.ArgumentParser(description="Backtest de la estrategia demo.")
    parser.add_argument("--symbol", default=settings.base_symbol)
    parser.add_argument("--timeframe", default=settings.timeframe)
    parser.add_argument("--train", type=float, default=0.7, help="fraccion de train (0..1)")
    parser.add_argument(
        "--strategy", default="demo", choices=list(STRATEGIES), help="estrategia a evaluar"
    )
    parser.add_argument("--start", help="fecha inicio YYYY-MM-DD (aislar una ventana)")
    parser.add_argument("--end", help="fecha fin YYYY-MM-DD")
    args = parser.parse_args()

    repo = CandleRepository(settings.database_url)
    candles = repo.get_candles(args.symbol, args.timeframe)
    start = date.fromisoformat(args.start) if args.start else None
    end = date.fromisoformat(args.end) if args.end else None
    if start or end:
        candles = slice_by_date(candles, start, end)
    if len(candles) < 80:
        print(
            f"Pocas velas ({len(candles)}). Baja mas o ampliá el rango: python -m app.data.cli "
            f"--symbol {args.symbol} --timeframe {args.timeframe} --limit 1000"
        )
        return

    strategy = STRATEGIES[args.strategy]()
    engine = BacktestEngine(settings, strategy)

    print(f"Backtest de '{strategy.name}' sobre {args.symbol} {args.timeframe}")
    print(
        f"Costos: fee {settings.taker_fee * 100:.2f}% | slippage {settings.slippage_pct * 100:.3f}%"
    )

    # 1. Historia completa
    full = engine.run(candles, args.symbol, args.timeframe)
    _print_result("Historia completa", full)

    # 2 + 3. Train / test
    train, test = split_candles(candles, args.train)
    res_train = engine.run(train, args.symbol, args.timeframe)
    res_test = engine.run(test, args.symbol, args.timeframe)
    _print_result(f"TRAIN ({args.train:.0%}, in-sample)", res_train)
    _print_result(f"TEST ({1 - args.train:.0%}, out-of-sample)", res_test)

    print("\n=== Lectura ===")
    _interpretar(res_train, res_test)


def _interpretar(train: BacktestResult, test: BacktestResult) -> None:
    if train.metrics.n_trades == 0 and test.metrics.n_trades == 0:
        print("  La estrategia casi no operó. Sin datos suficientes para afirmar nada.")
        print("  Esto es un resultado HONESTO: no encontramos edge, no lo inventamos.")
        return
    tr = train.metrics.return_pct * 100
    te = test.metrics.return_pct * 100
    print(f"  Train: {tr:+.2f}%  |  Test: {te:+.2f}%")
    if train.metrics.return_pct > 0 and test.metrics.return_pct <= 0:
        print("  ⚠️  Funciona en train pero NO en test: señal clasica de OVERFITTING.")
    elif test.metrics.return_pct > 0 and train.metrics.return_pct > 0:
        print("  Positivo en ambos. Prometedor, pero pocos trades no es prueba: mas datos.")
    else:
        print("  Sin edge claro. Recordatorio: la mayoria de las estrategias simples NO lo tienen.")


if __name__ == "__main__":
    main()
