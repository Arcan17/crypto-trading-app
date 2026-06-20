"""PaperBroker: ejecuta ordenes SIMULADAS, sin dinero real.

Responsabilidades:
  - Abrir trades aplicando slippage y fee de entrada.
  - En cada vela, revisar si algun trade abierto toco su SL o TP y cerrarlo.
  - Al cerrar, aplicar slippage y fee de salida, y actualizar el RiskState
    (equity, PnL diario, pico, contadores).
  - Guardar el historial (en memoria; opcionalmente en la base).

Contabilidad: el equity solo cambia cuando un trade se CIERRA (PnL realizado).
equity = equity_inicial + suma de pnl_net de los trades cerrados. Simple y exacto.

Regla anti-trampa para los fills por vela: si en la misma vela se tocan SL y TP,
asumimos que gano el STOP (peor caso). Nunca el resultado optimista.
"""

from __future__ import annotations

from datetime import datetime

from app.broker.base import Broker
from app.broker.costs import apply_slippage, fee
from app.config import Settings
from app.logs.decision_logger import DecisionLogger
from app.logs.setup import get_logger
from app.models.candle import Candle
from app.models.signal import Signal, SignalDirection
from app.models.trade import Trade, TradeStatus
from app.risk.state import RiskState

logger = get_logger("broker.paper")


class PaperBroker(Broker):
    """Broker simulado. Mantiene posiciones abiertas, historial y estado de riesgo."""

    def __init__(
        self,
        settings: Settings,
        state: RiskState,
        audit: DecisionLogger | None = None,
    ) -> None:
        self.s = settings
        self.state = state
        self.audit = audit or DecisionLogger()
        self.open_trades: list[Trade] = []
        self.closed_trades: list[Trade] = []

    # --- Apertura ----------------------------------------------------------

    def open(self, signal: Signal, quantity: float, now: datetime) -> Trade:
        """Abre una posicion simulada aplicando slippage y fee de entrada."""
        if not signal.is_actionable or signal.entry_price is None:
            raise ValueError("no se puede abrir una posicion desde una señal FLAT/sin entrada")

        is_buy = signal.direction is SignalDirection.LONG
        fill = apply_slippage(signal.entry_price, is_buy, self.s.slippage_pct)
        entry_fee = fee(fill * quantity, self.s.taker_fee)
        slip_cost = abs(fill - signal.entry_price) * quantity

        trade = Trade(
            symbol=signal.symbol,
            direction=signal.direction,
            entry_price=fill,
            quantity=quantity,
            opened_at=now,
            stop_loss=signal.stop_loss,
            take_profit=signal.take_profit,
            fees_paid=entry_fee,
            slippage_cost=slip_cost,
            strategy_name=signal.strategy_name,
            signal_confianza=signal.confianza,
        )
        self.open_trades.append(trade)

        # Actualizar estado de riesgo (contadores del dia).
        self.state.roll_day(now.date())
        self.state.trades_today += 1
        self.state.last_trade_at = now

        logger.info(
            "ABIERTO %s %s qty=%.6f @ %.2f (fee %.4f, slip %.4f)",
            trade.direction.value.upper(),
            trade.symbol,
            quantity,
            fill,
            entry_fee,
            slip_cost,
        )
        self.audit.log_event(
            "trade_open",
            f"Abierto {trade.direction.value} {trade.symbol}",
            symbol=trade.symbol,
            direction=trade.direction.value,
            quantity=quantity,
            entry_price=fill,
            stop_loss=trade.stop_loss,
            take_profit=trade.take_profit,
            entry_fee=entry_fee,
        )
        return trade

    # --- Monitoreo por vela ------------------------------------------------

    def mark(self, candle: Candle, now: datetime) -> list[Trade]:
        """Cierra los trades abiertos cuyo SL/TP se haya tocado en esta vela."""
        cerrados: list[Trade] = []
        for trade in list(self.open_trades):
            salida = self._check_exit(trade, candle)
            if salida is not None:
                price, reason = salida
                self._close(trade, price, reason, now)
                cerrados.append(trade)
        return cerrados

    def _check_exit(self, trade: Trade, candle: Candle) -> tuple[float, str] | None:
        """Determina si la vela tocó el SL o el TP. SL gana si ambos en la misma vela."""
        sl = trade.stop_loss
        tp = trade.take_profit

        if trade.direction is SignalDirection.LONG:
            toco_sl = sl is not None and candle.low <= sl
            toco_tp = tp is not None and candle.high >= tp
        else:  # SHORT
            toco_sl = sl is not None and candle.high >= sl
            toco_tp = tp is not None and candle.low <= tp

        # Anti-trampa: si ambos, asumimos el stop (peor caso).
        # Los asserts documentan (y mypy verifica) que el nivel no es None aqui.
        if toco_sl:
            assert sl is not None
            return sl, "stop_loss"
        if toco_tp:
            assert tp is not None
            return tp, "take_profit"
        return None

    # --- Cierre ------------------------------------------------------------

    def force_close(self, trade: Trade, price: float, reason: str, now: datetime) -> None:
        """Cierra manualmente una posicion (ej. fin del dia, decision humana)."""
        self._close(trade, price, reason, now)

    def _close(self, trade: Trade, exit_price: float, reason: str, now: datetime) -> None:
        # Al cerrar, la operacion es la inversa de la apertura:
        #   cerrar un LONG = vender;  cerrar un SHORT = comprar.
        is_buy = trade.direction is SignalDirection.SHORT
        fill = apply_slippage(exit_price, is_buy, self.s.slippage_pct)
        exit_fee = fee(fill * trade.quantity, self.s.taker_fee)
        slip_cost = abs(fill - exit_price) * trade.quantity

        trade.close(
            exit_price=fill, exit_reason=reason, fees=exit_fee, slippage=slip_cost, when=now
        )
        self.open_trades.remove(trade)
        self.closed_trades.append(trade)

        # Actualizar equity con el PnL realizado (neto de fees).
        pnl = trade.pnl_net or 0.0
        self.state.equity += pnl
        self.state.peak_equity = max(self.state.peak_equity, self.state.equity)
        self.state.roll_day(now.date())
        self.state.daily_pnl += pnl

        logger.info(
            "CERRADO %s %s @ %.2f (%s) pnl_net=%.4f equity=%.2f",
            trade.direction.value.upper(),
            trade.symbol,
            fill,
            reason,
            pnl,
            self.state.equity,
        )
        self.audit.log_event(
            "trade_close",
            f"Cerrado {trade.symbol} por {reason}",
            symbol=trade.symbol,
            exit_price=fill,
            reason=reason,
            pnl_net=round(pnl, 6),
            fees_total=round(trade.fees_paid, 6),
            equity=round(self.state.equity, 2),
        )

    # --- Utilidad ----------------------------------------------------------

    def open_count(self) -> int:
        return len(self.open_trades)

    def has_open(self) -> bool:
        return any(t.status is TradeStatus.OPEN for t in self.open_trades)
