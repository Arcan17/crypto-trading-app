"""Persistencia del historial de trades en SQLite.

Guardamos cada trade cerrado para tener un historial duradero que sobreviva al
proceso. Es la base del analisis posterior y de la auditoria de largo plazo.

Tabla aparte de las velas, en la misma base. Usa su propia Base declarativa.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from sqlalchemy import Float, String, create_engine, inspect, select, text
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from app.config import absolute_sqlite_url
from app.logs.setup import get_logger
from app.models.signal import SignalDirection
from app.models.trade import Trade, TradeStatus

logger = get_logger("broker.trade_storage")


class TradeBase(DeclarativeBase):
    pass


class TradeRow(TradeBase):
    """Fila de la tabla de trades."""

    __tablename__ = "trades"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(20), index=True)
    direction: Mapped[str] = mapped_column(String(8))
    status: Mapped[str] = mapped_column(String(8), index=True)
    entry_price: Mapped[float] = mapped_column(Float)
    quantity: Mapped[float] = mapped_column(Float)
    opened_at: Mapped[datetime] = mapped_column(index=True)
    stop_loss: Mapped[float | None] = mapped_column(Float, nullable=True)
    take_profit: Mapped[float | None] = mapped_column(Float, nullable=True)
    exit_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(nullable=True)
    exit_reason: Mapped[str | None] = mapped_column(String(20), nullable=True)
    fees_paid: Mapped[float] = mapped_column(Float)
    slippage_cost: Mapped[float] = mapped_column(Float)
    strategy_name: Mapped[str] = mapped_column(String(40))
    signal_confianza: Mapped[float | None] = mapped_column(Float, nullable=True)
    pnl_net: Mapped[float | None] = mapped_column(Float, nullable=True)


class TradeRepository:
    """Guarda y lee trades."""

    def __init__(self, database_url: str) -> None:
        database_url = absolute_sqlite_url(database_url)
        if database_url.startswith("sqlite:///") and ":memory:" not in database_url:
            db_file = Path(database_url.replace("sqlite:///", ""))
            db_file.parent.mkdir(parents=True, exist_ok=True)
        self.engine = create_engine(database_url)
        TradeBase.metadata.create_all(self.engine)
        self._ensure_schema()

    def _ensure_schema(self) -> None:
        """Migracion ligera: agrega columnas nuevas a una tabla 'trades' vieja.

        create_all() no modifica tablas existentes. Si el modelo gano columnas
        (ej. signal_confianza) y la tabla ya existia, las agregamos con ALTER.
        Auto-reparable: evita el error 'no such column' al evolucionar el schema.
        """
        insp = inspect(self.engine)
        if "trades" not in insp.get_table_names():
            return
        existentes = {c["name"] for c in insp.get_columns("trades")}
        for col in TradeRow.__table__.columns:
            if col.name not in existentes:
                tipo = col.type.compile(self.engine.dialect)
                with self.engine.begin() as conn:
                    conn.execute(text(f"ALTER TABLE trades ADD COLUMN {col.name} {tipo}"))
                logger.info("Migracion: agregada columna trades.%s (%s)", col.name, tipo)

    def save(self, trade: Trade) -> None:
        """Persiste un trade (tipicamente al cerrarlo)."""
        row = TradeRow(
            symbol=trade.symbol,
            direction=trade.direction.value,
            status=trade.status.value,
            entry_price=trade.entry_price,
            quantity=trade.quantity,
            opened_at=trade.opened_at,
            stop_loss=trade.stop_loss,
            take_profit=trade.take_profit,
            exit_price=trade.exit_price,
            closed_at=trade.closed_at,
            exit_reason=trade.exit_reason,
            fees_paid=trade.fees_paid,
            slippage_cost=trade.slippage_cost,
            strategy_name=trade.strategy_name,
            signal_confianza=trade.signal_confianza,
            pnl_net=trade.pnl_net,
        )
        with Session(self.engine) as session:
            session.add(row)
            session.commit()
        logger.info(
            "Trade guardado: %s %s pnl_net=%s", trade.symbol, trade.status.value, trade.pnl_net
        )

    def all_closed(self) -> list[Trade]:
        """Lee todos los trades cerrados como modelos Trade (para reportes)."""
        with Session(self.engine) as session:
            stmt = select(TradeRow).where(TradeRow.status == TradeStatus.CLOSED.value)
            rows = list(session.scalars(stmt))
        return [self._to_trade(r) for r in rows]

    @staticmethod
    def _to_trade(row: TradeRow) -> Trade:
        return Trade(
            symbol=row.symbol,
            direction=SignalDirection(row.direction),
            status=TradeStatus(row.status),
            entry_price=row.entry_price,
            quantity=row.quantity,
            opened_at=row.opened_at,
            stop_loss=row.stop_loss,
            take_profit=row.take_profit,
            exit_price=row.exit_price,
            closed_at=row.closed_at,
            exit_reason=row.exit_reason,
            fees_paid=row.fees_paid,
            slippage_cost=row.slippage_cost,
            strategy_name=row.strategy_name,
            signal_confianza=row.signal_confianza,
        )
