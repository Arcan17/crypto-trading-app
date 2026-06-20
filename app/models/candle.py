"""Modelo de una vela OHLCV.

OHLCV = Open, High, Low, Close, Volume. Es la unidad basica de datos de mercado:
resume todo lo que paso en un intervalo de tiempo (ej. 1 hora).

  - Open  : precio al inicio del intervalo
  - High  : precio maximo alcanzado
  - Low   : precio minimo alcanzado
  - Close : precio al final del intervalo
  - Volume: cantidad negociada en el intervalo

Validamos invariantes fisicas (high >= low, etc.) porque un dato corrupto
silenciosamente arruina cualquier indicador o backtest que lo use.
"""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel, model_validator


class Candle(BaseModel):
    """Una vela OHLCV validada."""

    timestamp: datetime  # inicio del intervalo, en UTC
    open: float
    high: float
    low: float
    close: float
    volume: float

    @model_validator(mode="after")
    def _check_ohlc_invariants(self) -> Candle:
        # Precios y volumen no pueden ser negativos
        for name in ("open", "high", "low", "close"):
            if getattr(self, name) <= 0:
                raise ValueError(f"{name} debe ser > 0, llego {getattr(self, name)}")
        if self.volume < 0:
            raise ValueError(f"volume no puede ser negativo: {self.volume}")

        # El maximo debe contener a todos; el minimo debe estar por debajo de todos
        if self.high < max(self.open, self.close, self.low):
            raise ValueError(f"high ({self.high}) menor que open/close/low")
        if self.low > min(self.open, self.close, self.high):
            raise ValueError(f"low ({self.low}) mayor que open/close/high")
        return self

    @classmethod
    def from_ccxt(cls, row: list[float]) -> Candle:
        """Crea una Candle desde el formato de CCXT.

        CCXT devuelve cada vela como [timestamp_ms, open, high, low, close, volume].
        """
        ts_ms, o, h, low, c, v = row
        return cls(
            timestamp=datetime.fromtimestamp(ts_ms / 1000, tz=UTC),
            open=o,
            high=h,
            low=low,
            close=c,
            volume=v,
        )
