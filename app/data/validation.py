"""Validacion de calidad de datos OHLCV.

Antes de calcular cualquier indicador o backtest, hay que desconfiar de los datos.
Los problemas tipicos que arruinan estrategias silenciosamente:

  - GAPS (huecos): faltan velas. Ej. serie horaria que salta de 10:00 a 13:00.
    Un indicador como RSI calculado sobre datos con huecos da valores erroneos.
  - DUPLICADOS: la misma vela dos veces. Infla el conteo y sesga promedios.
  - DESORDEN: velas fuera de orden cronologico. Rompe toda logica temporal.
  - ANOMALIAS: volumen cero (sospechoso en pares liquidos) o rangos imposibles
    (una vela que se mueve 40% en una hora puede ser un dato corrupto).

Esta es la base de la regla "no operar con datos dudosos". Aca solo DETECTAMOS
y reportamos; cada fase posterior decide que hacer con un reporte sucio.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from app.models.candle import Candle

# Cuanto dura cada vela segun su timeframe. Sirve para detectar huecos.
TIMEFRAME_DELTAS: dict[str, timedelta] = {
    "1m": timedelta(minutes=1),
    "5m": timedelta(minutes=5),
    "15m": timedelta(minutes=15),
    "30m": timedelta(minutes=30),
    "1h": timedelta(hours=1),
    "4h": timedelta(hours=4),
    "1d": timedelta(days=1),
}

# Umbrales heuristicos para anomalias (ajustables).
MAX_INTRACANDLE_RANGE = 0.30  # (high/low - 1) > 30% en una sola vela = sospechoso


def timeframe_to_ms(timeframe: str) -> int:
    """Duracion de un timeframe en milisegundos (para paginar pedidos a la API)."""
    delta = TIMEFRAME_DELTAS.get(timeframe)
    if delta is None:
        raise ValueError(f"timeframe desconocido: {timeframe!r}")
    return int(delta.total_seconds() * 1000)


@dataclass
class DataQualityReport:
    """Resultado de validar una serie de velas."""

    symbol: str
    timeframe: str
    total: int
    duplicates: list[datetime] = field(default_factory=list)
    gaps: list[tuple[datetime, datetime]] = field(default_factory=list)
    out_of_order: bool = False
    anomalies: list[str] = field(default_factory=list)

    @property
    def is_clean(self) -> bool:
        """True solo si no hay ningun problema detectado."""
        return (
            not self.duplicates and not self.gaps and not self.out_of_order and not self.anomalies
        )

    @property
    def missing_candles(self) -> int:
        """Estima cuantas velas faltan en total sumando todos los gaps."""
        delta = TIMEFRAME_DELTAS.get(self.timeframe)
        if delta is None:
            return 0
        total = 0
        for prev, nxt in self.gaps:
            total += int((nxt - prev) / delta) - 1
        return total

    def summary(self) -> str:
        """Resumen legible para logs y auditoria."""
        if self.is_clean:
            return f"{self.symbol} {self.timeframe}: {self.total} velas, datos LIMPIOS."
        partes = [f"{self.symbol} {self.timeframe}: {self.total} velas"]
        if self.gaps:
            partes.append(f"{len(self.gaps)} gaps (~{self.missing_candles} velas faltantes)")
        if self.duplicates:
            partes.append(f"{len(self.duplicates)} duplicados")
        if self.out_of_order:
            partes.append("DESORDEN temporal")
        if self.anomalies:
            partes.append(f"{len(self.anomalies)} anomalias")
        return " | ".join(partes)


def validate_candles(candles: list[Candle], timeframe: str) -> DataQualityReport:
    """Valida una serie de velas y devuelve un reporte de calidad.

    No modifica los datos: solo observa y reporta.
    """
    symbol = "?"  # las velas no traen symbol; el caller lo conoce
    report = DataQualityReport(symbol=symbol, timeframe=timeframe, total=len(candles))

    if not candles:
        report.anomalies.append("serie vacia: cero velas")
        return report

    delta = TIMEFRAME_DELTAS.get(timeframe)
    if delta is None:
        report.anomalies.append(f"timeframe desconocido: {timeframe}")
        return report

    # Recorremos pares consecutivos para detectar duplicados, desorden y gaps.
    for prev, curr in zip(candles, candles[1:], strict=False):
        diff = curr.timestamp - prev.timestamp
        if diff == timedelta(0):
            report.duplicates.append(curr.timestamp)
        elif diff < timedelta(0):
            report.out_of_order = True
        elif diff > delta:
            # Hay mas tiempo del esperado entre dos velas -> faltan velas.
            report.gaps.append((prev.timestamp, curr.timestamp))

    # Anomalias por vela individual.
    for c in candles:
        if c.volume == 0:
            report.anomalies.append(f"volumen cero en {c.timestamp.isoformat()}")
        if c.low > 0 and (c.high / c.low - 1) > MAX_INTRACANDLE_RANGE:
            rango_pct = round(100 * (c.high / c.low - 1), 1)
            report.anomalies.append(f"rango intra-vela {rango_pct}% en {c.timestamp.isoformat()}")

    return report
