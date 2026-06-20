"""Servicio de datos de mercado: orquesta exchange + validacion + storage.

Es el punto unico por donde entran los datos a la app. El flujo es siempre:

    1. BAJAR velas del exchange (con reintentos)
    2. VALIDAR calidad (gaps, duplicados, anomalias)
    3. AUDITAR el resultado (queda registro del estado de los datos)
    4. GUARDAR en la base (idempotente)

Nota de diseno: en Fase 2 guardamos los datos AUNQUE el reporte tenga problemas
(queremos el dato crudo para inspeccionarlo). Pero devolvemos el reporte para
que las fases de trading puedan negarse a operar si los datos estan sucios.
"""

from __future__ import annotations

from datetime import UTC, datetime

from app.data.storage import CandleRepository
from app.data.validation import DataQualityReport, timeframe_to_ms, validate_candles
from app.exchanges.base import MarketDataSource
from app.logs.decision_logger import DecisionLogger
from app.logs.setup import get_logger
from app.models.candle import Candle
from app.models.ticker import Ticker

logger = get_logger("market_data")


class MarketDataService:
    """Coordina la obtencion, validacion, auditoria y guardado de datos."""

    def __init__(
        self,
        exchange: MarketDataSource,
        repository: CandleRepository,
        audit: DecisionLogger | None = None,
    ) -> None:
        self.exchange = exchange
        self.repo = repository
        self.audit = audit or DecisionLogger()

    def update_ohlcv(self, symbol: str, timeframe: str, limit: int = 500) -> DataQualityReport:
        """Baja, valida, audita y guarda velas. Devuelve el reporte de calidad."""
        candles = self.exchange.fetch_ohlcv(symbol, timeframe, limit=limit)

        report = validate_candles(candles, timeframe)
        report.symbol = symbol  # el validador no conoce el symbol; lo completamos
        logger.info(report.summary())

        # Auditoria: dejamos registro del estado de los datos en este momento.
        self.audit.log_event(
            "data_quality",
            report.summary(),
            symbol=symbol,
            timeframe=timeframe,
            total=report.total,
            gaps=len(report.gaps),
            duplicates=len(report.duplicates),
            out_of_order=report.out_of_order,
            anomalies=len(report.anomalies),
            is_clean=report.is_clean,
        )

        if not report.is_clean:
            logger.warning(
                "Datos de %s %s NO estan limpios. Se guardan igual, pero "
                "revisar antes de usar para senales.",
                symbol,
                timeframe,
            )

        self.repo.save_candles(symbol, timeframe, candles)
        return report

    def backfill(
        self, symbol: str, timeframe: str, total_candles: int, batch_limit: int = 1000
    ) -> int:
        """Baja MUCHA historia paginando pedidos (la API limita ~1000 por request).

        Va pidiendo lotes hacia adelante desde una fecha de inicio calculada, hasta
        cubrir `total_candles` o llegar al presente. El guardado idempotente evita
        duplicados en los solapes. Devuelve cuantas velas NUEVAS se guardaron.
        """
        delta_ms = timeframe_to_ms(timeframe)
        now_ms = int(datetime.now(UTC).timestamp() * 1000)
        since = now_ms - total_candles * delta_ms

        total_saved = 0
        # Cota de seguridad para no quedar en bucle infinito ante respuestas raras.
        max_loops = total_candles // batch_limit + 3
        for _ in range(max_loops):
            candles = self.exchange.fetch_ohlcv(symbol, timeframe, limit=batch_limit, since=since)
            if not candles:
                break
            total_saved += self.repo.save_candles(symbol, timeframe, candles)
            last_ms = int(candles[-1].timestamp.timestamp() * 1000)
            next_since = last_ms + delta_ms
            # Cortar si el lote vino incompleto (no hay mas) o ya llegamos al presente.
            if len(candles) < batch_limit or next_since >= now_ms:
                break
            since = next_since

        guardadas = self.repo.count(symbol, timeframe)
        logger.info(
            "Backfill %s %s: %d velas nuevas, %d en total en la base.",
            symbol,
            timeframe,
            total_saved,
            guardadas,
        )
        self.audit.log_event(
            "backfill",
            f"Backfill {symbol} {timeframe}",
            symbol=symbol,
            timeframe=timeframe,
            nuevas=total_saved,
            total=guardadas,
        )
        return total_saved

    def get_stored(self, symbol: str, timeframe: str, limit: int | None = None) -> list[Candle]:
        """Lee velas ya guardadas en la base."""
        return self.repo.get_candles(symbol, timeframe, limit=limit)

    def current_ticker(self, symbol: str) -> Ticker:
        """Devuelve el ticker actual (precio, spread, volumen)."""
        ticker = self.exchange.fetch_ticker(symbol)
        logger.info(
            "Ticker %s: last=%.2f bid=%.2f ask=%.2f spread=%.4f%%",
            symbol,
            ticker.last,
            ticker.bid,
            ticker.ask,
            ticker.spread_pct,
        )
        return ticker
