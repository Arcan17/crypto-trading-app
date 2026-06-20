"""CLI de análisis señal vs resultado real.

    python -m app.analysis.cli

Lee los trades cerrados guardados y reporta:
  - desempeño por nivel de confianza (¿esta calibrada?),
  - desempeño por direccion (LONG vs SHORT),
  - totales.

Si no hay trades, te dice como generarlos (correr el paper en modo --auto, o un
backtest que persista, etc.).
"""

from __future__ import annotations

from app.analysis.signal_review import build_signal_review
from app.broker.trade_storage import TradeRepository
from app.config import get_settings
from app.logs.setup import setup_logging


def main() -> None:
    settings = get_settings()
    setup_logging(settings, quiet_console=True)

    repo = TradeRepository(settings.database_url)
    trades = repo.all_closed()
    if not trades:
        print("No hay trades cerrados guardados todavia.")
        print("Genera algunos con el paper en vivo:")
        print("  python -m app.live.cli tick --auto")
        return

    review = build_signal_review(trades)

    print(f"\n=== Señal vs resultado real ({review.total.n} trades) ===\n")
    print("Por nivel de confianza:")
    for b in review.by_confidence:
        print(f"  {b.summary()}")

    calib = review.calibrated()
    if calib is True:
        print("  -> Calibracion OK: a mas confianza, mejor expectancy.")
    elif calib is False:
        print("  -> ⚠️  Confianza NO calibrada: la alta confianza no gana mas. Revisar.")
    else:
        print("  -> Pocos datos para juzgar la calibracion.")

    print("\nPor direccion:")
    for b in review.by_direction:
        print(f"  {b.summary()}")

    print("\nTotal:")
    print(f"  {review.total.summary()}")


if __name__ == "__main__":
    main()
