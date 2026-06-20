"""Almacenamiento de velas en SQLite (SQLAlchemy 2.0, sincrono).

Decision clave: el guardado es IDEMPOTENTE. Guardar las mismas velas dos veces
no crea duplicados, gracias a una restriccion UNIQUE en (symbol, timeframe,
timestamp) + INSERT ... ON CONFLICT DO NOTHING.

Por que importa: vamos a bajar datos seguido y los rangos se solapan. Sin
idempotencia, la base se llenaria de duplicados y todo calculo posterior mentiria.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import (
    Float,
    String,
    UniqueConstraint,
    create_engine,
    func,
    select,
)
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from app.config import absolute_sqlite_url
from app.logs.setup import get_logger
from app.models.candle import Candle

logger = get_logger("storage")


class Base(DeclarativeBase):
    pass


class CandleRow(Base):
    """Fila de la tabla de velas."""

    __tablename__ = "candles"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(20), index=True)
    timeframe: Mapped[str] = mapped_column(String(5), index=True)
    timestamp: Mapped[datetime] = mapped_column(index=True)
    open: Mapped[float] = mapped_column(Float)
    high: Mapped[float] = mapped_column(Float)
    low: Mapped[float] = mapped_column(Float)
    close: Mapped[float] = mapped_column(Float)
    volume: Mapped[float] = mapped_column(Float)

    # Una vela queda definida univocamente por symbol+timeframe+timestamp.
    __table_args__ = (UniqueConstraint("symbol", "timeframe", "timestamp", name="uix_candle"),)


class CandleRepository:
    """Acceso a la tabla de velas: guardar y leer."""

    def __init__(self, database_url: str) -> None:
        # Resolver rutas relativas contra la raiz del proyecto (independiente del cwd).
        database_url = absolute_sqlite_url(database_url)
        # Para SQLite con archivo, asegurar que la carpeta exista.
        if database_url.startswith("sqlite:///") and ":memory:" not in database_url:
            db_file = Path(database_url.replace("sqlite:///", ""))
            db_file.parent.mkdir(parents=True, exist_ok=True)
        self.engine = create_engine(database_url)
        Base.metadata.create_all(self.engine)

    def save_candles(self, symbol: str, timeframe: str, candles: list[Candle]) -> int:
        """Guarda velas de forma idempotente. Devuelve cuantas se insertaron nuevas."""
        if not candles:
            return 0

        rows = [
            {
                "symbol": symbol,
                "timeframe": timeframe,
                "timestamp": c.timestamp,
                "open": c.open,
                "high": c.high,
                "low": c.low,
                "close": c.close,
                "volume": c.volume,
            }
            for c in candles
        ]

        with Session(self.engine) as session:
            antes = self._count(session, symbol, timeframe)
            stmt = sqlite_insert(CandleRow).values(rows)
            # ON CONFLICT DO NOTHING: si la vela ya existe, la ignora.
            stmt = stmt.on_conflict_do_nothing(index_elements=["symbol", "timeframe", "timestamp"])
            session.execute(stmt)
            session.commit()
            despues = self._count(session, symbol, timeframe)

        nuevas = despues - antes
        logger.info(
            "Guardadas %d velas nuevas de %s %s (%d ya existian)",
            nuevas,
            symbol,
            timeframe,
            len(candles) - nuevas,
        )
        return nuevas

    def get_candles(self, symbol: str, timeframe: str, limit: int | None = None) -> list[Candle]:
        """Lee velas ordenadas cronologicamente (mas antigua primero)."""
        with Session(self.engine) as session:
            stmt = (
                select(CandleRow)
                .where(CandleRow.symbol == symbol, CandleRow.timeframe == timeframe)
                .order_by(CandleRow.timestamp.asc())
            )
            if limit is not None:
                # Para limitar a las N mas recientes, traemos las ultimas y reordenamos.
                stmt = (
                    select(CandleRow)
                    .where(CandleRow.symbol == symbol, CandleRow.timeframe == timeframe)
                    .order_by(CandleRow.timestamp.desc())
                    .limit(limit)
                )
                rows = list(session.scalars(stmt))
                rows.reverse()
            else:
                rows = list(session.scalars(stmt))
        return [self._to_candle(r) for r in rows]

    def count(self, symbol: str, timeframe: str) -> int:
        with Session(self.engine) as session:
            return self._count(session, symbol, timeframe)

    @staticmethod
    def _count(session: Session, symbol: str, timeframe: str) -> int:
        stmt = (
            select(func.count())
            .select_from(CandleRow)
            .where(CandleRow.symbol == symbol, CandleRow.timeframe == timeframe)
        )
        return session.scalar(stmt) or 0

    @staticmethod
    def _to_candle(row: CandleRow) -> Candle:
        # SQLite no guarda timezone; reasignamos UTC al leer para ser consistentes.
        ts = row.timestamp
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=UTC)
        return Candle(
            timestamp=ts,
            open=row.open,
            high=row.high,
            low=row.low,
            close=row.close,
            volume=row.volume,
        )
