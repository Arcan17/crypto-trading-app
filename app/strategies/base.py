"""Interfaz base de estrategia.

Una estrategia recibe velas y devuelve una Signal EXPLICABLE. No ejecuta nada,
no toca dinero: solo opina, y debe justificar su opinion (por_que_si, por_que_no,
confianza, invalidacion).

Separar "decidir" de "ejecutar" es deliberado: la estrategia genera la idea,
el risk manager la valida (Fase 4) y el broker la ejecuta en papel (Fase 5).
Cada parte se testea y se audita por separado.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.models.candle import Candle
from app.models.signal import Signal
from app.models.trade import Trade


class Strategy(ABC):
    """Contrato que cumple toda estrategia."""

    name: str = "base"

    @abstractmethod
    def generate(self, candles: list[Candle], symbol: str, timeframe: str) -> Signal:
        """Analiza las velas y devuelve una señal explicable.

        Debe devolver SIEMPRE una Signal (puede ser FLAT con sus razones).
        Nunca debe lanzar por falta de datos: si no hay suficientes velas,
        devolver FLAT explicando que falta historial.
        """

    def should_exit(self, candles: list[Candle], trade: Trade) -> bool:
        """¿La estrategia quiere CERRAR esta posicion abierta en esta vela?

        Default: False (la posicion solo se cierra por SL/TP del broker). Las
        estrategias que necesitan "dejar correr" las ganancias (trend following)
        sobrescriben esto para salir cuando la tendencia se da vuelta, en vez de
        cortar con un take-profit fijo.

        Recibe las velas hasta la actual (inclusive) y el TRADE abierto (que sabe
        su direccion y que estrategia lo abrio, util para el router de regimen).
        No debe mirar el futuro: usa solo `candles`.
        """
        return False
