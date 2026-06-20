"""Modelo de un ticker: foto instantanea del precio actual de un mercado.

Conceptos clave del libro de ordenes (order book):

  - bid : el precio mas ALTO que alguien esta dispuesto a PAGAR (comprador)
  - ask : el precio mas BAJO al que alguien esta dispuesto a VENDER (vendedor)
  - last: el precio de la ULTIMA operacion ejecutada

  - spread = ask - bid
      Es el "peaje" de entrar y salir. Si comprás al ask y vendés al bid
      inmediatamente, perdés el spread. En mercados liquidos (BTC/USDT) es
      diminuto; en mercados iliquidos puede comerse tu ganancia.

El spread es una medida directa de LIQUIDEZ: spread chico = mucha liquidez.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class Ticker(BaseModel):
    """Foto instantanea del precio de un simbolo."""

    symbol: str
    timestamp: datetime
    last: float  # precio de la ultima operacion
    bid: float  # mejor precio de compra
    ask: float  # mejor precio de venta
    volume_24h: float = 0.0  # volumen negociado en las ultimas 24h

    @property
    def spread(self) -> float:
        """Diferencia absoluta entre ask y bid (el peaje de operar)."""
        return self.ask - self.bid

    @property
    def mid(self) -> float:
        """Precio medio entre bid y ask. Referencia 'justa' del valor."""
        return (self.ask + self.bid) / 2

    @property
    def spread_pct(self) -> float:
        """Spread como % del precio medio.

        Es la forma comparable entre activos: un spread de $5 en BTC ($65k)
        es minusculo (0.008%), pero $5 en un activo de $10 es enorme (50%).
        """
        if self.mid == 0:
            return 0.0
        return round(100 * self.spread / self.mid, 4)

    @classmethod
    def from_ccxt(cls, symbol: str, data: dict) -> Ticker:
        """Crea un Ticker desde el dict que devuelve ccxt.fetch_ticker()."""
        ts_ms = data.get("timestamp") or 0
        return cls(
            symbol=symbol,
            timestamp=datetime.fromtimestamp(ts_ms / 1000) if ts_ms else datetime.now(),
            last=data["last"],
            bid=data["bid"],
            ask=data["ask"],
            volume_24h=data.get("quoteVolume") or 0.0,
        )
