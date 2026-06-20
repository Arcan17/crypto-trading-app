"""CLI demo del Risk Manager: cadena completa datos -> señal -> decision de riesgo.

Uso (necesita velas en la base):
    python -m app.risk.cli --symbol BTC/USDT --timeframe 1h

Muestra:
  1. La señal de la estrategia demo.
  2. La decision del risk manager (aprobar/rechazar + razones), con event-risk gate.
  3. Un ejemplo concreto de position sizing al precio actual, para ver la matematica.

NO ejecuta ninguna operacion. Solo valida y registra en la auditoria.
"""

from __future__ import annotations

import argparse
from datetime import UTC, datetime

from app.config import get_settings
from app.data.storage import CandleRepository
from app.indicators.atr import atr
from app.logs.decision_logger import DecisionLogger
from app.logs.setup import setup_logging
from app.news.static_calendar import StaticEventCalendar
from app.risk.position_sizing import calculate_position_size
from app.risk.risk_manager import RiskManager
from app.risk.state import RiskState
from app.strategies.demo_pullback import DemoPullbackStrategy


def main() -> None:
    settings = get_settings()
    setup_logging(settings, quiet_console=True)

    parser = argparse.ArgumentParser(description="Demo del risk manager.")
    parser.add_argument("--symbol", default=settings.base_symbol)
    parser.add_argument("--timeframe", default=settings.timeframe)
    args = parser.parse_args()

    repo = CandleRepository(settings.database_url)
    candles = repo.get_candles(args.symbol, args.timeframe)
    if not candles:
        print(f"No hay velas de {args.symbol} {args.timeframe}. Baja datos con app.data.cli.")
        return

    # 1. Señal de la estrategia demo.
    signal = DemoPullbackStrategy().generate(candles, args.symbol, args.timeframe)

    # 2. Risk manager con event-risk gate (calendario economico).
    calendar = StaticEventCalendar(settings.economic_calendar_path)
    rm = RiskManager(settings, event_calendar=calendar)
    state = RiskState.initial(settings.paper_starting_balance)
    now = datetime.now(UTC)
    decision = rm.evaluate(signal, state, now, data_is_clean=True)

    print(f"\n=== Señal ({signal.strategy_name}) ===")
    print(f"  Direccion: {signal.direction.value.upper()}  Confianza: {signal.confianza}")

    print("\n=== Decision de riesgo ===")
    print(f"  Aprobada: {decision.approved}")
    for r in decision.reasons:
        print(f"    - {r}")

    # 3. Ejemplo concreto de position sizing al precio actual (educativo).
    precio = candles[-1].close
    atr_series = atr(candles, 14)
    atr_val = atr_series[-1] or (precio * 0.01)
    stop = precio - 1.5 * atr_val  # stop a 1.5 x ATR
    pos = calculate_position_size(
        equity=settings.paper_starting_balance,
        risk_per_trade=settings.risk_per_trade,
        entry_price=precio,
        stop_loss=stop,
        max_position_pct=settings.max_position_pct,
    )
    print("\n=== Ejemplo de position sizing (al precio actual) ===")
    print(f"  Equity simulado : {settings.paper_starting_balance:.2f} USDT")
    print(
        f"  Riesgo por trade: {settings.risk_per_trade * 100:.1f}%  ->  {pos.risk_amount:.2f} USDT"
    )
    print(f"  Precio entrada  : {precio:.2f}")
    print(f"  ATR(14)         : {atr_val:.2f}  ->  stop a 1.5xATR = {stop:.2f}")
    print(f"  Cantidad        : {pos.quantity:.6f} {args.symbol.split('/')[0]}")
    print(f"  Notional        : {pos.notional:.2f} USDT")
    print(f"  Si toca el stop, perdes ~{pos.risk_amount:.2f} USDT (= tu riesgo definido)")

    DecisionLogger().log_event(
        "risk_decision",
        f"Decision de riesgo para {args.symbol}",
        symbol=args.symbol,
        **decision.as_dict(),
    )
    print("\nDecision registrada en la auditoria (logs/decisions.jsonl).")


if __name__ == "__main__":
    main()
