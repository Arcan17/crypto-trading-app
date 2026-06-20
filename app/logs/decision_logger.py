"""Decision logger — cimiento de la AUDITORIA INTERNA.

Cada vez que la app toma una decision (operar O no operar), la registramos
en un archivo JSONL (un objeto JSON por linea). Guardamos el razonamiento
completo, no solo el resultado.

Por que JSONL y no la base de datos todavia:
  - es append-only: nunca reescribimos, solo agregamos -> trazabilidad inmutable
  - es legible por humanos y por pandas a la vez
  - sobrevive aunque la DB falle

En Fase 8 cruzaremos estas decisiones con el resultado real (señal vs realidad)
para medir si la estrategia funciona y detectar si se esta "rompiendo" (drift).
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from app.config import PROJECT_ROOT
from app.models.signal import Signal


class DecisionLogger:
    """Registra decisiones de trading en un archivo JSONL append-only."""

    def __init__(self, path: str | Path = "logs/decisions.jsonl") -> None:
        self.path = (PROJECT_ROOT / path).resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def log_signal(self, signal: Signal, extra: dict | None = None) -> None:
        """Registra una senal con todo su razonamiento explicable."""
        record: dict[str, object] = {
            "ts": datetime.now(UTC).isoformat(),
            "type": "signal",
            "symbol": signal.symbol,
            "direction": signal.direction.value,
            "actionable": signal.is_actionable,
            "confianza": signal.confianza,
            "entry_price": signal.entry_price,
            "stop_loss": signal.stop_loss,
            "take_profit": signal.take_profit,
            "risk_reward": signal.risk_reward,
            "por_que_si": signal.por_que_si,
            "por_que_no": signal.por_que_no,
            "invalidacion": signal.invalidacion,
            "strategy": signal.strategy_name,
        }
        if extra:
            record["extra"] = extra
        self._append(record)

    def log_event(self, event_type: str, message: str, **fields: object) -> None:
        """Registra un evento generico de auditoria (ej. kill-switch disparado)."""
        record = {
            "ts": datetime.now(UTC).isoformat(),
            "type": event_type,
            "message": message,
            **fields,
        }
        self._append(record)

    def _append(self, record: dict) -> None:
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")

    def read_all(self) -> list[dict]:
        """Lee todas las decisiones registradas (para reportes / auditoria)."""
        if not self.path.exists():
            return []
        with self.path.open("r", encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]
