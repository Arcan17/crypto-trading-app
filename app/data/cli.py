"""CLI para bajar datos de mercado reales y guardarlos.

Uso:
    python -m app.data.cli                       # usa symbol/timeframe del .env
    python -m app.data.cli --symbol ETH/USDT --timeframe 15m --limit 300

Este es el unico lugar de Fase 2 que toca la red de verdad.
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
    logger = setup_logging(settings, quiet_console=True)

    parser = argparse.ArgumentParser(description="Baja velas OHLCV y las guarda.")
    parser.add_argument("--symbol", default=settings.base_symbol)
    parser.add_argument("--timeframe", default=settings.timeframe)
    parser.add_argument("--limit", type=int, default=500)
    parser.add_argument("--ticker", action="store_true", help="Tambien mostrar ticker actual")
    args = parser.parse_args()

    service = MarketDataService(
        exchange=BinanceExchange(),
        repository=CandleRepository(settings.database_url),
        audit=DecisionLogger(),
    )

    logger.info("Bajando %s %s (limit=%d)...", args.symbol, args.timeframe, args.limit)
    report = service.update_ohlcv(args.symbol, args.timeframe, limit=args.limit)

    print("\n=== Reporte de calidad de datos ===")
    print(report.summary())
    if not report.is_clean:
        if report.gaps:
            print(f"  Gaps: {report.gaps[:5]}{' ...' if len(report.gaps) > 5 else ''}")
        if report.anomalies:
            print(f"  Anomalias: {report.anomalies[:5]}")

    guardadas = service.get_stored(args.symbol, args.timeframe)
    print(f"\nTotal en base para {args.symbol} {args.timeframe}: {len(guardadas)} velas")
    if guardadas:
        print(f"  Mas antigua: {guardadas[0].timestamp}  close={guardadas[0].close}")
        print(f"  Mas reciente: {guardadas[-1].timestamp}  close={guardadas[-1].close}")

    if args.ticker:
        ticker = service.current_ticker(args.symbol)
        print(f"\n=== Ticker {args.symbol} ===")
        print(f"  Precio (last): {ticker.last}")
        print(f"  Bid / Ask:     {ticker.bid} / {ticker.ask}")
        print(f"  Spread:        {ticker.spread:.2f} ({ticker.spread_pct}%)")


if __name__ == "__main__":
    main()
