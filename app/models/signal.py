"""Modelo de una senal de trading EXPLICABLE.

Una senal nunca es solo "compra" o "vende". Para aprender y para auditar,
cada senal debe responder cuatro preguntas:

  1. por_que_si        -> razones a favor de entrar
  2. por_que_no        -> razones en contra / riesgos
  3. confianza         -> que tan fuerte es la senal (0..1)
  4. invalidacion      -> que precio/condicion mata la idea

Esto es el cimiento de la "auditoria interna": guardamos el razonamiento,
no solo la decision. Asi despues podemos comparar senal vs resultado real.
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, Field


class SignalDirection(StrEnum):
    """Direccion de la senal.

    LONG  = apostar a que el precio sube
    SHORT = apostar a que el precio baja
    FLAT  = no hacer nada (tambien es una decision, y se audita)
    """

    LONG = "long"
    SHORT = "short"
    FLAT = "flat"


class Signal(BaseModel):
    """Senal explicable generada por una estrategia."""

    symbol: str
    direction: SignalDirection
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))

    # Precios de referencia (None si la senal es FLAT)
    entry_price: float | None = None
    stop_loss: float | None = None
    take_profit: float | None = None

    # Explicabilidad — el nucleo del aprendizaje y la auditoria
    confianza: float = Field(ge=0.0, le=1.0)
    por_que_si: list[str] = Field(default_factory=list)
    por_que_no: list[str] = Field(default_factory=list)
    invalidacion: str | None = None

    # Estrategia que la genero (para trazabilidad)
    strategy_name: str = "unknown"

    @property
    def is_actionable(self) -> bool:
        """True si la senal propone realmente entrar (no es FLAT)."""
        return self.direction is not SignalDirection.FLAT

    @property
    def risk_reward(self) -> float | None:
        """Ratio riesgo/beneficio (R:R) si hay entrada, SL y TP.

        R:R = (distancia a take_profit) / (distancia a stop_loss).
        Un R:R de 2 significa que arriesgamos 1 para ganar 2.
        """
        if self.entry_price is None or self.stop_loss is None or self.take_profit is None:
            return None
        riesgo = abs(self.entry_price - self.stop_loss)
        beneficio = abs(self.take_profit - self.entry_price)
        if riesgo == 0:
            return None
        return round(beneficio / riesgo, 2)
