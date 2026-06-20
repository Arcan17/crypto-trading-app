"""Router de regimen: elige la estrategia segun el momento del grafico.

La meta-estrategia que pediste: detecta el REGIMEN del mercado con el ADX y
enruta a la sub-estrategia adecuada.

  - ADX >= trend_threshold  -> TENDENCIA  -> usa la estrategia de trend-following
  - ADX <= range_threshold  -> RANGO      -> usa la estrategia de mean-reversion
  - en el medio (zona gris) -> incierto   -> NO opera (FLAT)

Para las salidas: una posicion abierta la cerro UNA sub-estrategia (sabemos cual
por trade.strategy_name). Despachamos el should_exit a esa misma sub-estrategia,
asi cada trade se gestiona con la logica con la que se abrio.

RECORDATORIO HONESTO: esto agrega parametros (los umbrales del ADX) y el ADX
lagea. Mas piezas no garantizan edge. Lo medimos contra Buy & Hold como siempre.
"""

from __future__ import annotations

from app.indicators.adx import adx
from app.models.candle import Candle
from app.models.signal import Signal, SignalDirection
from app.models.trade import Trade
from app.strategies.base import Strategy
from app.strategies.mean_reversion import MeanReversionStrategy
from app.strategies.trend_following import DonchianTrendStrategy

ADX_PERIOD = 14
TREND_THRESHOLD = 25.0
RANGE_THRESHOLD = 20.0


class RegimeRouter(Strategy):
    """Enruta entre trend-following y mean-reversion segun el ADX."""

    name = "regime_router"

    def __init__(
        self,
        trend: Strategy | None = None,
        mean_reversion: Strategy | None = None,
        adx_period: int = ADX_PERIOD,
        trend_threshold: float = TREND_THRESHOLD,
        range_threshold: float = RANGE_THRESHOLD,
    ) -> None:
        self.trend = trend or DonchianTrendStrategy()
        self.mean_reversion = mean_reversion or MeanReversionStrategy()
        self.adx_period = adx_period
        self.trend_threshold = trend_threshold
        self.range_threshold = range_threshold
        # Mapa para despachar salidas por el nombre de quien abrio el trade.
        self._by_name = {self.trend.name: self.trend, self.mean_reversion.name: self.mean_reversion}

    def _regime_adx(self, candles: list[Candle]) -> float | None:
        return adx(candles, self.adx_period)[-1]

    def generate(self, candles: list[Candle], symbol: str, timeframe: str) -> Signal:
        adx_val = self._regime_adx(candles)
        if adx_val is None:
            return Signal(
                symbol=symbol,
                direction=SignalDirection.FLAT,
                confianza=0.0,
                por_que_no=["ADX en warm-up: regimen desconocido"],
                strategy_name=self.name,
            )

        if adx_val >= self.trend_threshold:
            sig = self.trend.generate(candles, symbol, timeframe)
            regimen = f"TENDENCIA (ADX {adx_val:.0f})"
        elif adx_val <= self.range_threshold:
            sig = self.mean_reversion.generate(candles, symbol, timeframe)
            regimen = f"RANGO (ADX {adx_val:.0f})"
        else:
            return Signal(
                symbol=symbol,
                direction=SignalDirection.FLAT,
                confianza=0.0,
                por_que_no=[f"zona gris (ADX {adx_val:.0f}): regimen incierto, no operar"],
                strategy_name=self.name,
            )

        # Anotamos el regimen detectado en la explicacion (trazabilidad).
        sig.por_que_si = [f"regimen: {regimen}", *sig.por_que_si]
        return sig

    def should_exit(self, candles: list[Candle], trade: Trade) -> bool:
        # Despachar a la sub-estrategia que abrio el trade.
        sub = self._by_name.get(trade.strategy_name)
        if sub is None:
            return False
        return sub.should_exit(candles, trade)
