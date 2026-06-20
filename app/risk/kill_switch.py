"""Kill-switch: el freno de emergencia.

Si el drawdown (caida desde el pico de capital) supera un umbral, el sistema se
DETIENE: no abre mas posiciones. Es la ultima linea de defensa contra una racha
catastrofica o un bug en la logica.

Filosofia: preferimos parar de mas (y revisar con calma) que seguir operando
mientras la cuenta se desangra. Reactivar el kill-switch es una decision
CONSCIENTE y manual, nunca automatica.

Nota: el kill-switch NO cierra posiciones abiertas (de eso se encargan los stops
de cada trade). Solo impide ABRIR nuevas. Cerrar todo de golpe en panico suele
empeorar la ejecucion.
"""

from __future__ import annotations

from app.logs.setup import get_logger
from app.risk.state import RiskState

logger = get_logger("risk.kill_switch")


def check_kill_switch(state: RiskState, max_drawdown: float) -> bool:
    """Evalua si el kill-switch debe estar activo.

    Devuelve True si el sistema debe estar frenado. Una vez disparado, queda
    disparado (no se desactiva solo aunque el equity se recupere un poco).
    """
    if state.kill_switch_triggered:
        return True

    if state.drawdown >= max_drawdown:
        state.kill_switch_triggered = True
        logger.error(
            "KILL-SWITCH DISPARADO: drawdown %.1f%% >= umbral %.1f%%. "
            "No se abriran nuevas posiciones. Revisar manualmente.",
            state.drawdown * 100,
            max_drawdown * 100,
        )
        return True

    return False
