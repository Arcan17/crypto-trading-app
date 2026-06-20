"""Abstraccion de calendario de eventos (event-risk gate).

Por que las noticias entran como FILTRO DE RIESGO y no como señal de entrada:

  Los eventos macro de alto impacto (FOMC, datos de inflacion CPI, decisiones de
  tasas) son PROGRAMADOS: se sabe la fecha y hora de antemano. Cuando ocurren,
  pasan tres cosas casi siempre:
    1. La volatilidad explota (el precio salta violentamente en segundos).
    2. El spread se abre (entrar/salir cuesta mucho mas).
    3. La direccion es impredecible (una buena noticia puede hacer caer el precio).

  Entrar justo antes de uno de estos eventos es apostar a cara o cruz con peor
  ejecucion. La decision disciplinada es NO abrir posiciones nuevas en esa ventana.
  Eso es lo que hace el event-risk gate.

Definimos una interfaz abstracta para que la fuente del calendario sea
intercambiable: hoy un archivo local con fechas conocidas, manana una API real
(implementando la misma interfaz, sin tocar el risk manager).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from enum import StrEnum

from pydantic import BaseModel


class EventImpact(StrEnum):
    """Impacto esperado de un evento sobre el mercado."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class EconomicEvent(BaseModel):
    """Un evento programado que puede mover el mercado."""

    name: str
    timestamp: datetime  # cuando ocurre, en UTC
    impact: EventImpact

    def is_within(self, now: datetime, window: timedelta) -> bool:
        """True si `now` esta dentro de +/- `window` del evento."""
        return abs(self.timestamp - now) <= window


class EventCalendar(ABC):
    """Fuente de eventos economicos programados."""

    @abstractmethod
    def all_events(self) -> list[EconomicEvent]:
        """Devuelve todos los eventos conocidos."""

    def high_impact_near(self, now: datetime, window: timedelta) -> list[EconomicEvent]:
        """Eventos de ALTO impacto dentro de +/- `window` de `now`."""
        return [
            e
            for e in self.all_events()
            if e.impact is EventImpact.HIGH and e.is_within(now, window)
        ]
