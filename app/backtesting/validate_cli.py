"""Validacion multi-activo: ¿la estrategia es robusta o solo funciono en BTC?

    python -m app.backtesting.validate_cli --strategy regime \
        --symbols BTC/USDT,ETH/USDT,SOL/USDT,BNB/USDT

Una estrategia que solo anda en un activo y un periodo NO es edge, es suerte.
Este comando corre la misma estrategia en varios simbolos y tabula:
  - retorno de la estrategia vs Buy & Hold (¿le gana al benchmark?),
  - drawdown de cada uno (¿preserva capital cuando el mercado cae?).

La pregunta clave: en los activos/periodos donde el B&H sufre, ¿la estrategia
protege el capital? Eso es lo que estos sistemas deben hacer.
"""

from __future__ import annotations

import argparse

from app.backtesting.cli import STRATEGIES
from app.backtesting.engine import BacktestEngine
from app.config import get_settings
from app.data.storage import CandleRepository
from app.logs.setup import setup_logging

DEFAULT_SYMBOLS = "BTC/USDT,ETH/USDT,SOL/USDT,BNB/USDT"


def main() -> None:
    settings = get_settings()
    setup_logging(settings, quiet_console=True)

    parser = argparse.ArgumentParser(description="Validacion multi-activo de una estrategia.")
    parser.add_argument("--strategy", default="regime", choices=list(STRATEGIES))
    parser.add_argument("--symbols", default=DEFAULT_SYMBOLS, help="lista separada por comas")
    parser.add_argument("--timeframe", default="1d")
    args = parser.parse_args()

    repo = CandleRepository(settings.database_url)
    symbols = [s.strip() for s in args.symbols.split(",") if s.strip()]

    print(f"Validacion de '{args.strategy}' en {args.timeframe} sobre {len(symbols)} activos\n")
    header = (
        f"{'Activo':<11}{'Trades':>7}{'Estrategia':>12}{'BuyHold':>11}"
        f"{'DD-est':>8}{'DD-B&H':>8}  Veredicto"
    )
    print(header)
    print("-" * len(header))

    for sym in symbols:
        candles = repo.get_candles(sym, args.timeframe)
        if len(candles) < 80:
            print(f"{sym:<11}  (sin datos suficientes: {len(candles)} velas)")
            continue

        res = BacktestEngine(settings, STRATEGIES[args.strategy]()).run(
            candles, sym, args.timeframe
        )
        m = res.metrics

        # Veredicto honesto:
        if res.buy_hold_return_pct < 0:
            # En un activo/periodo bajista: lo que importa es preservar capital.
            ok = res.metrics.return_pct > res.buy_hold_return_pct
            veredicto = "preserva capital" if ok else "peor que aguantar"
        else:
            ok = res.beats_buy_hold_risk_adjusted
            veredicto = "mejor risk-adj." if ok else "no supera B&H"

        print(
            f"{sym:<11}{m.n_trades:>7}{m.return_pct * 100:>11.1f}%"
            f"{res.buy_hold_return_pct * 100:>10.1f}%"
            f"{m.max_drawdown * 100:>7.1f}%{res.buy_hold_max_drawdown * 100:>7.1f}%  {veredicto}"
        )

    print(
        "\nLectura: en activos donde B&H cae, mirar si la estrategia PRESERVA capital "
        "(menor caida). En los alcistas, comparar risk-adjusted (Calmar)."
    )


if __name__ == "__main__":
    main()
