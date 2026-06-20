"""Configuracion central de la app.

Se carga desde variables de entorno / archivo .env y se valida con Pydantic.
Si un valor es invalido, la app FALLA AL ARRANCAR en vez de operar con basura.
Esto es a proposito: en trading, una config silenciosamente mal puesta cuesta dinero.
"""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Raiz del proyecto (este archivo vive en app/config.py -> subimos un nivel)
PROJECT_ROOT = Path(__file__).resolve().parent.parent


def absolute_sqlite_url(url: str) -> str:
    """Convierte una URL SQLite con ruta relativa en una ABSOLUTA respecto al proyecto.

    Asi la app encuentra la base sin importar desde que carpeta se ejecute
    (ej. el dashboard lanzado desde otro directorio). No toca :memory: ni
    rutas ya absolutas ni otros motores (Postgres, etc.).
    """
    prefix = "sqlite:///"
    if not url.startswith(prefix) or ":memory:" in url:
        return url
    raw = url[len(prefix) :]
    path = Path(raw)
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    return f"{prefix}{path.resolve()}"


class TradingMode(StrEnum):
    """Modos de operacion soportados.

    PAPER = simulado, sin dinero real. LIVE = dinero real (bloqueado por ahora).
    """

    PAPER = "paper"
    LIVE = "live"


class Settings(BaseSettings):
    """Configuracion validada de la aplicacion.

    Cada campo tiene un rango razonable. Los validadores impiden valores
    peligrosos (riesgo negativo, riesgo > 100%, modo live sin estar listos, etc.).
    """

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Modo ---
    trading_mode: TradingMode = TradingMode.PAPER

    # --- Exchange / mercado ---
    exchange_id: str = "binance"
    base_symbol: str = "BTC/USDT"
    timeframe: str = "1h"

    # --- Capital y riesgo ---
    paper_starting_balance: float = Field(default=1000.0, gt=0)
    risk_per_trade: float = Field(default=0.01, gt=0, le=0.10)
    max_daily_loss: float = Field(default=0.03, gt=0, le=0.50)
    max_trades_per_day: int = Field(default=5, ge=1, le=100)
    kill_switch_drawdown: float = Field(default=0.20, gt=0, le=1.0)
    # Maximo % del equity que una sola posicion puede ocupar (spot, sin leverage)
    max_position_pct: float = Field(default=0.95, gt=0, le=1.0)
    # Tiempo minimo entre trades (evita sobre-operar por impulso)
    cooldown_minutes: int = Field(default=15, ge=0)

    # --- Costos de operar (fees y slippage) ---
    # Comision taker del exchange por operar (0.001 = 0.1%, tipica de Binance spot)
    taker_fee: float = Field(default=0.001, ge=0, le=0.01)
    # Slippage estimado por orden de mercado (0.0005 = 0.05%), siempre en contra
    slippage_pct: float = Field(default=0.0005, ge=0, le=0.05)

    # --- Noticias / eventos (event-risk gate) ---
    # No abrir posiciones dentro de esta ventana alrededor de un evento de alto impacto
    event_block_minutes: int = Field(default=60, ge=0)
    economic_calendar_path: str = "app/news/economic_calendar.json"

    # --- Notificaciones (Telegram, opcional) ---
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    # --- Almacenamiento ---
    database_url: str = "sqlite:///data_store/trading.db"

    # --- Logging ---
    log_level: str = "INFO"
    log_file: str = "logs/app.log"

    # --- Claves privadas (no se usan todavia) ---
    exchange_api_key: str = ""
    exchange_api_secret: str = ""

    @field_validator("log_level")
    @classmethod
    def _valid_log_level(cls, v: str) -> str:
        valid = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        upper = v.upper()
        if upper not in valid:
            raise ValueError(f"log_level invalido: {v!r}. Validos: {sorted(valid)}")
        return upper

    @field_validator("timeframe")
    @classmethod
    def _valid_timeframe(cls, v: str) -> str:
        valid = {"1m", "5m", "15m", "30m", "1h", "4h", "1d"}
        if v not in valid:
            raise ValueError(f"timeframe invalido: {v!r}. Validos: {sorted(valid)}")
        return v

    @model_validator(mode="after")
    def _block_live_trading(self) -> Settings:
        """Barrera de seguridad: el modo LIVE esta deshabilitado por codigo.

        No alcanza con poner TRADING_MODE=live en el .env. El trading real
        recien se habilita en Fase 9, tras paper trading validado, y requerira
        quitar esta barrera de forma explicita y consciente.
        """
        if self.trading_mode is TradingMode.LIVE:
            raise ValueError(
                "TRADING_MODE=live esta BLOQUEADO. La app solo opera en 'paper'. "
                "El trading real se habilita en Fase 9 tras validacion completa."
            )
        return self

    @property
    def is_paper(self) -> bool:
        return self.trading_mode is TradingMode.PAPER

    @property
    def db_path(self) -> Path:
        """Ruta absoluta del archivo SQLite (si aplica)."""
        # sqlite+aiosqlite:///data_store/trading.db -> data_store/trading.db
        raw = self.database_url.split(":///")[-1]
        return (PROJECT_ROOT / raw).resolve()

    def redacted(self) -> dict[str, object]:
        """Dump de la config con secretos ocultos, apto para loggear."""
        data = self.model_dump()
        for secret in ("exchange_api_key", "exchange_api_secret"):
            if data.get(secret):
                data[secret] = "***REDACTED***"
            else:
                data[secret] = "(vacio)"
        return data


def get_settings() -> Settings:
    """Construye y devuelve la configuracion validada.

    Lanza pydantic.ValidationError si algun valor es invalido.
    """
    return Settings()
