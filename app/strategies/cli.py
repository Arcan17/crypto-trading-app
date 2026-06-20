"""CLI demo: calcula indicadores sobre velas guardadas y genera una señal.

Uso (necesita velas en la base, bajalas antes con `python -m app.data.cli`):
    python -m app.strategies.cli --symbol BTC/USDT --timeframe 1h

Muestra el snapshot de indicadores y la señal explicable, y la registra en la
auditoria (logs/decisions.jsonl). NO ejecuta ninguna operacion.
"""

from __future__ import annotations

import argparse

from app.config import get_settings
from app.data.storage import CandleRepository
from app.indicators.snapshot import compute_snapshot
from app.logs.decision_logger import DecisionLogger
from app.logs.setup import setup_logging
from app.strategies.demo_pullback import DemoPullbackStrategy


def main() -> None:
    settings = get_settings()
    setup_logging(settings, quiet_console=True)

    parser = argparse.ArgumentParser(description="Genera una señal demo desde la base.")
    parser.add_argument("--symbol", default=settings.base_symbol)
    parser.add_argument("--timeframe", default=settings.timeframe)
    args = parser.parse_args()

    repo = CandleRepository(settings.database_url)
    candles = repo.get_candles(args.symbol, args.timeframe)
    if not candles:
        print(f"No hay velas de {args.symbol} {args.timeframe} en la base.")
        print(
            "Baja datos primero:  python -m app.data.cli "
            f"--symbol {args.symbol} --timeframe {args.timeframe}"
        )
        return

    snap = compute_snapshot(candles, args.symbol, args.timeframe, ema_slow_period=50)
    print(f"\n=== Indicadores ({args.symbol} {args.timeframe}, {len(candles)} velas) ===")
    for k, v in snap.as_dict().items():
        print(f"  {k:12}: {v}")

    strategy = DemoPullbackStrategy()
    signal = strategy.generate(candles, args.symbol, args.timeframe)

    print(f"\n=== Señal ({strategy.name}) ===")
    print(f"  Direccion : {signal.direction.value.upper()}")
    print(f"  Confianza : {signal.confianza}")
    if signal.is_actionable:
        print(f"  Entrada   : {signal.entry_price}")
        print(f"  Stop loss : {signal.stop_loss}")
        print(f"  Take profit: {signal.take_profit}")
        print(f"  R:R       : {signal.risk_reward}")
    print("  Por que SI:")
    for r in signal.por_que_si or ["(ninguna)"]:
        print(f"    + {r}")
    print("  Por que NO:")
    for r in signal.por_que_no or ["(ninguna)"]:
        print(f"    - {r}")
    if signal.invalidacion:
        print(f"  Invalidacion: {signal.invalidacion}")

    DecisionLogger().log_signal(signal, extra=snap.as_dict())
    print("\nSeñal registrada en la auditoria (logs/decisions.jsonl).")
    print(
        "\n⚠️  Recordatorio: la estrategia demo NO es un edge validado. Solo ilustra el mecanismo."
    )


if __name__ == "__main__":
    main()
