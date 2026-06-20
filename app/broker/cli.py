"""Demo escenificado del PaperBroker.

Muestra la contabilidad completa con un escenario controlado: un trade ganador
y uno perdedor, con fees y slippage reales, y el reporte final. Es deterministico
a proposito (no usa la red) para que se entienda la matematica de la ejecucion.

    python -m app.broker.cli

El backtest sobre historia real (que MIDE si la estrategia sirve) llega en Fase 6.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.broker.paper_broker import PaperBroker
from app.broker.report import build_report
from app.broker.trade_storage import TradeRepository
from app.config import get_settings
from app.logs.setup import setup_logging
from app.models.candle import Candle
from app.models.signal import Signal, SignalDirection

NOW = datetime(2026, 6, 18, 12, 0, tzinfo=UTC)


def _candle(high: float, low: float, ts: datetime) -> Candle:
    return Candle(timestamp=ts, open=low, high=high, low=low, close=(high + low) / 2, volume=10)


def main() -> None:
    settings = get_settings()
    setup_logging(settings, quiet_console=True)

    from app.risk.state import RiskState

    state = RiskState.initial(settings.paper_starting_balance)
    broker = PaperBroker(settings, state)
    repo = TradeRepository(settings.database_url)

    print(f"Capital inicial: {state.equity:.2f} USDT")
    print(f"Fees: {settings.taker_fee * 100:.2f}% | Slippage: {settings.slippage_pct * 100:.3f}%\n")

    # --- Trade 1: ganador (toca take profit) ---
    sig1 = Signal(
        symbol="BTC/USDT",
        direction=SignalDirection.LONG,
        entry_price=60000,
        stop_loss=59000,
        take_profit=62000,
        confianza=0.7,
        strategy_name="demo",
    )
    t1 = broker.open(sig1, quantity=0.01, now=NOW)
    print(f"Trade 1 abierto: LONG 0.01 BTC @ {t1.entry_price:.2f} (con slippage)")
    broker.mark(
        _candle(high=62100, low=60500, ts=NOW + timedelta(hours=2)), now=NOW + timedelta(hours=2)
    )
    print(f"  -> cerrado por {t1.exit_reason} @ {t1.exit_price:.2f}  pnl_net={t1.pnl_net:+.2f}\n")

    # --- Trade 2: perdedor (toca stop loss) ---
    sig2 = Signal(
        symbol="BTC/USDT",
        direction=SignalDirection.LONG,
        entry_price=61500,
        stop_loss=60800,
        take_profit=63000,
        confianza=0.6,
        strategy_name="demo",
    )
    t2 = broker.open(sig2, quantity=0.01, now=NOW + timedelta(hours=3))
    print(f"Trade 2 abierto: LONG 0.01 BTC @ {t2.entry_price:.2f} (con slippage)")
    broker.mark(
        _candle(high=61600, low=60700, ts=NOW + timedelta(hours=4)), now=NOW + timedelta(hours=4)
    )
    print(f"  -> cerrado por {t2.exit_reason} @ {t2.exit_price:.2f}  pnl_net={t2.pnl_net:+.2f}\n")

    # Persistir historial
    for t in broker.closed_trades:
        repo.save(t)

    # Reporte
    rep = build_report(broker.closed_trades)
    cambio = state.equity - settings.paper_starting_balance
    print("=== Reporte ===")
    print(f"  {rep.summary()}")
    print(f"  Equity final: {state.equity:.2f} USDT ({cambio:+.2f})")
    print(f"  Drawdown actual: {state.drawdown * 100:.2f}%")
    print("\nHistorial guardado en la base. Decisiones en logs/decisions.jsonl.")
    print("⚠️  Escenario ilustrativo: NO mide edge. Eso es el backtest (Fase 6).")


if __name__ == "__main__":
    main()
