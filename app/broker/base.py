"""Interfaz abstracta de broker.

Un broker EJECUTA ordenes. Separamos la interfaz de la implementacion para que:
  - PaperBroker (Fase 5) simule, sin dinero real.
  - LiveBroker (Fase 9) opere de verdad, cumpliendo EXACTAMENTE el mismo contrato.

El resto del sistema habla con esta interfaz. El dia que cambiemos paper por live,
nada mas cambia. Y mientras tanto, el live ni existe: el contrato deja claro que
abrir/cerrar es lo unico que un broker hace.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime

from app.models.candle import Candle
from app.models.signal import Signal
from app.models.trade import Trade


class Broker(ABC):
    """Contrato de ejecucion de ordenes."""

    @abstractmethod
    def open(self, signal: Signal, quantity: float, now: datetime) -> Trade:
        """Abre una posicion para la señal con la cantidad dada."""

    @abstractmethod
    def mark(self, candle: Candle, now: datetime) -> list[Trade]:
        """Procesa una vela nueva: cierra posiciones cuyo SL/TP se haya tocado.

        Devuelve la lista de trades cerrados en esta vela.
        """

    @abstractmethod
    def force_close(self, trade: Trade, price: float, reason: str, now: datetime) -> None:
        """Cierra manualmente una posicion abierta al precio dado."""
