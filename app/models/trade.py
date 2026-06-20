"""Modelo de un trade (operacion) simulado.

Un trade tiene un ciclo de vida: se ABRE a un precio, vive un rato, y se CIERRA.
El PnL (Profit and Loss = ganancia o perdida) recien existe cuando cierra.

Conceptos clave que modelamos aca:
  - fees     : comision que cobra el exchange por operar (entrada y salida)
  - slippage : diferencia entre el precio que querias y el que ejecutaste
  - PnL neto : ganancia DESPUES de descontar fees. Es la unica que importa.

Sin fees ni slippage un backtest miente. Por eso van en el modelo desde el dia uno.
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, Field

from app.models.signal import SignalDirection


class TradeStatus(StrEnum):
    OPEN = "open"
    CLOSED = "closed"


class Trade(BaseModel):
    """Una operacion simulada con su contabilidad completa."""

    symbol: str
    direction: SignalDirection
    status: TradeStatus = TradeStatus.OPEN

    # Apertura
    entry_price: float
    quantity: float  # cantidad del activo (ej. 0.01 BTC)
    opened_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    # Niveles de gestion de riesgo definidos al abrir
    stop_loss: float | None = None
    take_profit: float | None = None

    # Cierre (None mientras esta abierto)
    exit_price: float | None = None
    closed_at: datetime | None = None
    exit_reason: str | None = None  # "take_profit", "stop_loss", "manual", ...

    # Costos reales de operar
    fees_paid: float = 0.0
    slippage_cost: float = 0.0

    # Trazabilidad hacia la senal que lo origino
    strategy_name: str = "unknown"
    signal_confianza: float | None = None

    @property
    def notional(self) -> float:
        """Valor nominal de la posicion al abrir = precio * cantidad."""
        return self.entry_price * self.quantity

    @property
    def pnl_gross(self) -> float | None:
        """PnL bruto (sin descontar fees), solo si el trade esta cerrado.

        LONG  gana si exit > entry. SHORT gana si exit < entry.
        """
        if self.exit_price is None:
            return None
        diff = self.exit_price - self.entry_price
        if self.direction is SignalDirection.SHORT:
            diff = -diff
        return diff * self.quantity

    @property
    def pnl_net(self) -> float | None:
        """PnL neto = bruto - fees. La unica cifra que importa de verdad."""
        gross = self.pnl_gross
        if gross is None:
            return None
        return gross - self.fees_paid

    @property
    def pnl_pct(self) -> float | None:
        """PnL neto como % del valor nominal invertido."""
        net = self.pnl_net
        if net is None or self.notional == 0:
            return None
        return round(100 * net / self.notional, 4)

    def close(
        self,
        exit_price: float,
        exit_reason: str,
        fees: float = 0.0,
        slippage: float = 0.0,
        when: datetime | None = None,
    ) -> None:
        """Cierra el trade y registra los costos de la salida.

        `when` permite fijar el momento del cierre (clave en backtest: debe ser
        el timestamp de la vela historica, no la hora real). Por defecto, ahora.
        """
        if self.status is TradeStatus.CLOSED:
            raise ValueError("El trade ya esta cerrado")
        self.exit_price = exit_price
        self.exit_reason = exit_reason
        self.fees_paid += fees
        self.slippage_cost += slippage
        self.closed_at = when or datetime.now(UTC)
        self.status = TradeStatus.CLOSED
