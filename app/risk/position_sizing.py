"""Position sizing basado en riesgo.

La pregunta no es "cuanto quiero comprar" sino "cuanto puedo PERDER si me equivoco".
A partir de eso se deduce la cantidad. Formula:

    riesgo_en_$     = equity * risk_per_trade        (cuanto estoy dispuesto a perder)
    riesgo_x_unidad = |entry - stop_loss|            (cuanto pierdo por unidad si toca el stop)
    cantidad        = riesgo_en_$ / riesgo_x_unidad

Asi, si el stop se toca, la perdida es EXACTAMENTE riesgo_en_$, sin importar el
precio del activo. Stop mas amplio -> posicion mas chica (mismo riesgo).

Tope adicional (spot, sin leverage): la posicion no puede valer mas que el equity
disponible (max_position_pct). No se puede comprar lo que no se tiene.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class PositionSize:
    """Resultado del calculo de tamaño de posicion."""

    quantity: float  # unidades del activo a operar
    risk_amount: float  # cuanto se pierde si toca el stop ($)
    notional: float  # valor total de la posicion = quantity * entry ($)
    capped_by_equity: bool  # True si el tope de equity recorto la posicion


def calculate_position_size(
    equity: float,
    risk_per_trade: float,
    entry_price: float,
    stop_loss: float,
    max_position_pct: float = 0.95,
) -> PositionSize:
    """Calcula cuantas unidades operar para arriesgar exactamente risk_per_trade.

    Lanza ValueError si los datos hacen imposible un sizing seguro (stop igual a
    la entrada, valores no positivos, etc.). Mejor fallar que operar a ciegas.
    """
    if equity <= 0:
        raise ValueError("equity debe ser > 0")
    if not (0 < risk_per_trade <= 1):
        raise ValueError("risk_per_trade debe estar en (0, 1]")
    if entry_price <= 0:
        raise ValueError("entry_price debe ser > 0")

    riesgo_x_unidad = abs(entry_price - stop_loss)
    if riesgo_x_unidad == 0:
        raise ValueError("stop_loss no puede ser igual a entry_price (riesgo cero indefinido)")

    risk_amount = equity * risk_per_trade
    quantity = risk_amount / riesgo_x_unidad

    # Tope por equity: no operar mas de lo que el capital permite (sin leverage).
    max_notional = equity * max_position_pct
    notional = quantity * entry_price
    capped = False
    if notional > max_notional:
        quantity = max_notional / entry_price
        notional = quantity * entry_price
        capped = True

    return PositionSize(
        quantity=quantity,
        risk_amount=risk_amount,
        notional=notional,
        capped_by_equity=capped,
    )
