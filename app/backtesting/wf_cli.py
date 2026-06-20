"""CLI de walk-forward sobre la estrategia trend (Donchian).

    python -m app.backtesting.wf_cli --symbol BTC/USDT --timeframe 1d --windows 5

Optimiza los parametros del Donchian (periodo de breakout, de salida y
multiplicador del stop) en cada ventana de entreno, y los valida en la siguiente.
El veredicto: ¿el retorno out-of-sample se parece al in-sample, o se desploma?
"""

from __future__ import annotations

import argparse

from app.backtesting.walk_forward import walk_forward
from app.config import get_settings
from app.data.storage import CandleRepository
from app.logs.setup import setup_logging
from app.strategies.trend_following import DonchianTrendStrategy

# Grid de parametros del Donchian (chico a proposito: menos combos, menos overfit).
GRID: dict[str, list] = {
    "entry_period": [10, 20, 40],
    "exit_period": [5, 10, 20],
    "atr_stop_mult": [1.5, 2.0, 3.0],
}


def _factory(params: dict) -> DonchianTrendStrategy:
    return DonchianTrendStrategy(
        entry_period=params["entry_period"],
        exit_period=params["exit_period"],
        atr_stop_mult=params["atr_stop_mult"],
    )


def main() -> None:
    settings = get_settings()
    setup_logging(settings, quiet_console=True)

    parser = argparse.ArgumentParser(description="Walk-forward del trend (Donchian).")
    parser.add_argument("--symbol", default=settings.base_symbol)
    parser.add_argument("--timeframe", default="1d")
    parser.add_argument("--windows", type=int, default=5)
    args = parser.parse_args()

    repo = CandleRepository(settings.database_url)
    candles = repo.get_candles(args.symbol, args.timeframe)
    if len(candles) < 60 * (args.windows + 1):
        print(f"Pocas velas ({len(candles)}) para {args.windows} ventanas. Baja mas (backfill).")
        return

    n_combos = len(GRID["entry_period"]) * len(GRID["exit_period"]) * len(GRID["atr_stop_mult"])
    print(f"Walk-forward trend sobre {args.symbol} {args.timeframe} | {args.windows} ventanas")
    print(f"Grid: {n_combos} combinaciones\n")

    res = walk_forward(settings, _factory, GRID, candles, args.symbol, args.timeframe, args.windows)

    print(f"{'Ventana':<8}{'Entreno':>10}{'Validacion':>12}   Mejores params (in-sample)")
    for w in res.windows:
        p = w.best_params
        params = f"entry={p['entry_period']} exit={p['exit_period']} stop={p['atr_stop_mult']}xATR"
        print(
            f"{w.index + 1:<8}{w.train_return * 100:>9.2f}%{w.test_return * 100:>11.2f}%   "
            f"{params}  ({w.test_trades} trades)"
        )

    print("\n=== Veredicto ===")
    print(f"  Retorno promedio en ENTRENO (in-sample):    {res.avg_train_return * 100:+.2f}%")
    print(f"  Retorno promedio en VALIDACION (out-sample): {res.avg_test_return * 100:+.2f}%")
    print(f"  Brecha de overfitting (entreno - validacion): {res.overfitting_gap * 100:+.2f} pts")
    if res.oos_metrics:
        print(f"  Agregado out-of-sample: {res.oos_metrics.summary()}")

    gap = res.overfitting_gap
    if res.avg_test_return <= 0:
        print("\n  -> La validacion es <= 0: optimizar NO produjo edge fuera de muestra.")
    elif gap > abs(res.avg_test_return):
        print("\n  -> Entreno muy por encima de validacion: fuerte señal de OVERFITTING.")
    else:
        print("\n  -> Validacion positiva y cercana al entreno: los parametros generalizan algo.")
    print("  (Igual: pocas ventanas/trades NO son prueba. Y comparar siempre vs Buy & Hold.)")


if __name__ == "__main__":
    main()
