"""CLI del paper trading en vivo (forward test).

    # Una iteracion sobre UN activo (recomienda; opera solo con --auto):
    python -m app.live.cli tick --strategy regime --symbol BTC/USDT --timeframe 1d
    python -m app.live.cli tick --strategy regime --symbol BTC/USDT --timeframe 1d --auto

    # Una iteracion sobre VARIOS activos en paralelo (cada uno con su cuenta):
    python -m app.live.cli tick --strategy regime --symbols BTC/USDT,ETH/USDT,SOL/USDT,BNB/USDT \
        --timeframe 1d --auto

    # Loop continuo cada N segundos:
    python -m app.live.cli loop --strategy regime --timeframe 1d --interval 3600

    # Confirmar una señal pendiente (modo manual, un activo):
    python -m app.live.cli confirm --symbol BTC/USDT

    # Ver cómo va el forward test (días, equity, trades, calibración):
    python -m app.live.cli status

SIEMPRE es paper (sin dinero real). Por defecto NO opera: recomienda y explica.
Con --auto abre posiciones en paper. La estrategia por defecto es 'regime'
(la mas prometedora segun el backtest); el forward test mide si eso se sostiene.

MULTI-ACTIVO: cada símbolo lleva su PROPIA cuenta paper ($1000) en su propio
archivo de sesión. Son experimentos independientes: así juntamos trades ~4x más
rápido y comparamos cada activo contra su propio backtest sin que se mezclen.
"""

from __future__ import annotations

import argparse
import time

from app.broker.trade_storage import TradeRepository
from app.config import PROJECT_ROOT, get_settings
from app.data.storage import CandleRepository
from app.exchanges.binance import BinanceExchange
from app.live.runner import LivePaperRunner, TickResult
from app.live.session import LiveSession
from app.live.status import build_status
from app.logs.decision_logger import DecisionLogger
from app.logs.setup import setup_logging
from app.news.static_calendar import StaticEventCalendar
from app.notify.factory import build_notifier
from app.strategies.base import Strategy
from app.strategies.demo_pullback import DemoPullbackStrategy
from app.strategies.mean_reversion import MeanReversionStrategy
from app.strategies.regime_router import RegimeRouter
from app.strategies.trend_following import DonchianTrendStrategy

SESSION_DIR = PROJECT_ROOT / "data_store"
# Cesta por defecto del forward test multi-activo (mismos activos que la validacion).
DEFAULT_SYMBOLS = "BTC/USDT,ETH/USDT,SOL/USDT,BNB/USDT"

STRATEGIES: dict[str, type[Strategy]] = {
    "demo": DemoPullbackStrategy,
    "trend": DonchianTrendStrategy,
    "range": MeanReversionStrategy,
    "regime": RegimeRouter,
}


def _slug(symbol: str) -> str:
    """BTC/USDT -> BTC-USDT (apto para nombre de archivo)."""
    return symbol.replace("/", "-")


def _unslug(name: str) -> str:
    """BTC-USDT -> BTC/USDT (inverso de _slug)."""
    return name.replace("-", "/")


def _session_path_for(symbol: str) -> str:
    """Ruta del archivo de sesión propio de cada símbolo."""
    return str(SESSION_DIR / f"live_session_{_slug(symbol)}.json")


def _discover_session_symbols() -> list[str]:
    """Símbolos que ya tienen una sesión de forward test en disco."""
    found = []
    for p in sorted(SESSION_DIR.glob("live_session_*.json")):
        name = p.stem.removeprefix("live_session_")
        found.append(_unslug(name))
    return found


def _parse_symbols(args: argparse.Namespace) -> list[str]:
    """Lista de símbolos a operar: --symbols (plural) tiene prioridad sobre --symbol."""
    raw = args.symbols if args.symbols else args.symbol
    return [s.strip() for s in raw.split(",") if s.strip()]


def _build_runner(settings, strategy_name: str, session_path: str) -> LivePaperRunner:
    return LivePaperRunner(
        settings=settings,
        strategy=STRATEGIES[strategy_name](),
        exchange=BinanceExchange(),
        candle_repo=CandleRepository(settings.database_url),
        trade_repo=TradeRepository(settings.database_url),
        session_path=session_path,
        event_calendar=StaticEventCalendar(settings.economic_calendar_path),
        audit=DecisionLogger(),
        notifier=build_notifier(settings),
    )


def _print_tick(res: TickResult, auto: bool) -> None:
    print(f"\n[{res.symbol} {res.timeframe}] precio {res.price:,.2f} | equity {res.equity:,.2f}")
    print(f"  Señal: {res.signal.direction.value.upper()} (confianza {res.signal.confianza})")
    print(f"  Modo: {'AUTO' if auto else 'MANUAL (solo recomienda)'}")
    for a in res.alerts:
        print(f"  • {a}")


def _print_status(settings) -> None:
    symbols = _discover_session_symbols()
    if not symbols:
        print("\nAún no hay ninguna sesión de forward test. Arrancá con:")
        print("  make paper-multi-auto")
        return

    all_trades = TradeRepository(settings.database_url).all_closed()

    print("\n=== Forward test multi-activo ===\n")
    total_start = 0.0
    total_equity = 0.0
    total_closed = 0

    for sym in symbols:
        session = LiveSession.load_or_init(_session_path_for(sym), settings.paper_starting_balance)
        sym_trades = [t for t in all_trades if t.symbol == sym]
        st = build_status(session, sym_trades)
        total_start += st.starting_balance
        total_equity += st.equity
        total_closed += st.closed_trades
        print(f"  {sym:<10} {st.summary()}")

    print("\n  --- Portfolio combinado ---")
    ret = (total_equity / total_start - 1.0) if total_start > 0 else 0.0
    print(
        f"  Capital inicial total: {total_start:.2f} | "
        f"equity total: {total_equity:.2f} ({ret * 100:+.2f}%)"
    )
    print(f"  Trades cerrados (todos los activos): {total_closed}")
    if total_closed == 0:
        print("\n  Aún sin trades cerrados. Dejalo correr: con ~4 activos en 1d,")
        print("  esperá semanas para los primeros trades y ~2 años para una muestra seria.")
    print("\n  (Compará cada activo contra su backtest: ¿la realidad se parece o es peor?)")


def _tick_symbols(
    settings, strategy_name: str, symbols: list[str], timeframe: str, auto: bool
) -> None:
    """Corre un tick por cada símbolo, cada uno contra su propia sesión."""
    for sym in symbols:
        runner = _build_runner(settings, strategy_name, _session_path_for(sym))
        res = runner.tick(sym, timeframe, auto_open=auto)
        _print_tick(res, auto)


def main() -> None:
    settings = get_settings()
    setup_logging(settings, quiet_console=True)

    parser = argparse.ArgumentParser(description="Paper trading en vivo (siempre simulado).")
    parser.add_argument(
        "command",
        choices=["tick", "loop", "confirm", "status"],
        help="tick=una vez; loop=continuo; confirm=ejecutar pendiente; status=ver avance",
    )
    parser.add_argument("--symbol", default=settings.base_symbol, help="un solo activo")
    parser.add_argument(
        "--symbols", default="", help="varios activos separados por comas (tiene prioridad)"
    )
    parser.add_argument("--timeframe", default=settings.timeframe)
    parser.add_argument("--strategy", default="regime", choices=list(STRATEGIES))
    parser.add_argument(
        "--auto", action="store_true", help="abrir posiciones en paper (sino solo alerta)"
    )
    parser.add_argument(
        "--interval", type=int, default=3600, help="segundos entre ticks (modo loop)"
    )
    args = parser.parse_args()

    if args.command == "status":
        _print_status(settings)
        return

    symbols = _parse_symbols(args)
    print("⚠️  PAPER TRADING — sin dinero real.")
    print(f"Estrategia: {args.strategy} | {'AUTO' if args.auto else 'MANUAL (solo recomienda)'}")
    print(f"Activos: {', '.join(symbols)}")

    if args.command == "confirm":
        # confirm es por activo: usa el primero de la lista (normalmente --symbol).
        sym = symbols[0]
        runner = _build_runner(settings, args.strategy, _session_path_for(sym))
        opened = runner.confirm()
        if opened is None:
            print(f"\nNo hay señal pendiente de confirmacion para {sym}.")
        else:
            print(
                f"\n✅ Confirmado: {opened.direction.value.upper()} {opened.symbol} "
                f"qty {opened.quantity:.6f} @ {opened.entry_price:.2f}"
            )
        return

    if args.command == "tick":
        _tick_symbols(settings, args.strategy, symbols, args.timeframe, args.auto)
        return

    # loop continuo
    print(f"\nLoop cada {args.interval}s. Ctrl+C para detener.")
    try:
        while True:
            _tick_symbols(settings, args.strategy, symbols, args.timeframe, args.auto)
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nLoop detenido por el usuario. Las sesiones quedaron guardadas.")


if __name__ == "__main__":
    main()
