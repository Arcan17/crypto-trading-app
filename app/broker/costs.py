"""Costos de ejecucion: slippage y fees.

Aislados en funciones puras para poder testearlos a mano. Estos numeros chicos
son los que separan un backtest creible de uno que miente.
"""

from __future__ import annotations


def apply_slippage(price: float, is_buy: bool, slippage_pct: float) -> float:
    """Ajusta el precio de ejecucion por slippage. Siempre juega EN CONTRA.

    - Comprar (is_buy=True)  -> ejecutas mas CARO:  price * (1 + slippage)
    - Vender (is_buy=False)  -> ejecutas mas BARATO: price * (1 - slippage)
    """
    if is_buy:
        return price * (1 + slippage_pct)
    return price * (1 - slippage_pct)


def fee(notional: float, fee_pct: float) -> float:
    """Comision sobre el valor nominal de la orden (precio * cantidad)."""
    return abs(notional) * fee_pct
