"""Calendario economico desde un archivo JSON local.

Como los eventos macro de alto impacto son PROGRAMADOS (FOMC, CPI tienen fecha
publicada con meses de anticipacion), un archivo estatico es una fuente legitima
y 100% testeable: sin red, sin API key, deterministico.

Mas adelante podemos agregar un adaptador de API real (CryptoPanic, un calendario
economico, etc.) que implemente la misma interfaz EventCalendar, y el risk
manager no se entera del cambio.

Formato del JSON (lista de eventos):
    [
      {"name": "FOMC rate decision", "timestamp": "2026-06-17T18:00:00+00:00",
       "impact": "high"},
      ...
    ]
"""

from __future__ import annotations

import json
from pathlib import Path

from app.config import PROJECT_ROOT
from app.logs.setup import get_logger
from app.news.base import EconomicEvent, EventCalendar

logger = get_logger("news.calendar")


class StaticEventCalendar(EventCalendar):
    """Calendario leido de un archivo JSON. Si el archivo no existe, va vacio."""

    def __init__(self, path: str | Path) -> None:
        self.path = (PROJECT_ROOT / path).resolve()
        self._events = self._load()

    def _load(self) -> list[EconomicEvent]:
        if not self.path.exists():
            logger.warning(
                "Calendario economico no encontrado en %s. Sin eventos: el "
                "event-risk gate quedara inactivo.",
                self.path,
            )
            return []
        with self.path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        eventos = [EconomicEvent(**item) for item in data]
        logger.info("Calendario economico cargado: %d eventos.", len(eventos))
        return eventos

    def all_events(self) -> list[EconomicEvent]:
        return self._events
