"""CLI de backfill: baja historial largo de uno o varios timeframes.

    python -m app.data.backfill --symbol BTC/USDT --timeframes 1h,4h,1d --candles 3000

Un backtest con 200 velas no prueba casi nada. Con miles, las metricas empiezan
a tener significancia estadistica. Este comando pagina los pedidos a Binance
(que limita ~1000 por request) y guarda todo de forma idempotente.
"""

from __future__ import annotations

import argparse

from app.config import get_settings
from app.data.market_data import MarketDataService
from app.data.storage import CandleRepository
from app.exchanges.binance import BinanceExchange
from app.logs.decision_logger import DecisionLogger
from app.logs.setup import setup_logging


def main() -> None:
    settings = get_settings()
    setup_logging(settings, quiet_console=True)

    parser = argparse.ArgumentParser(description="Backfill de historial largo.")
    parser.add_argument("--symbol", default=settings.base_symbol)
    parser.add_argument(
        "--timeframes", default=settings.timeframe, help="lista separada por comas, ej. 1h,4h,1d"
    )
    parser.add_argument("--candles", type=int, default=3000, help="velas a bajar por timeframe")
    args = parser.parse_args()

    service = MarketDataService(
        exchange=BinanceExchange(),
        repository=CandleRepository(settings.database_url),
        audit=DecisionLogger(),
    )

    timeframes = [t.strip() for t in args.timeframes.split(",") if t.strip()]
    print(f"Backfill de {args.symbol}: {args.candles} velas x {timeframes}\n")
    for tf in timeframes:
        print(f"  {tf}... ", end="", flush=True)
        nuevas = service.backfill(args.symbol, tf, args.candles)
        total = len(service.get_stored(args.symbol, tf))
        print(f"{nuevas} nuevas, {total} en total")

    print("\nListo. Probá un backtest:")
    print(f"  python -m app.backtesting.cli --symbol {args.symbol} --timeframe {timeframes[0]}")


if __name__ == "__main__":
    main()
