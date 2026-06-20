"""Señal vs resultado real: ¿las recomendaciones funcionaron?

Durante todo el proyecto guardamos el razonamiento de cada señal (confianza,
direccion). Ahora cerramos el lazo: cruzamos lo que el sistema RECOMENDO con lo
que PASO en la realidad (los trades cerrados).

Dos preguntas que responde:

  1. ¿La CONFIANZA esta calibrada? Si las señales de alta confianza no ganan mas
     que las de baja, la confianza es ruido y hay que arreglarla o ignorarla.
  2. ¿Hay sesgo por DIRECCION? Quizas el sistema acierta en LONG pero pierde en
     SHORT (o al reves), y conviene operar solo un lado.

Es la base de la mejora continua: medir, no suponer.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.models.trade import Trade

# Cortes de los buckets de confianza (bajo / medio / alto).
CONFIDENCE_BUCKETS = [(0.0, 0.5, "baja"), (0.5, 0.75, "media"), (0.75, 1.01, "alta")]


@dataclass
class Bucket:
    """Resultados agrupados (por confianza o por direccion)."""

    label: str
    n: int = 0
    wins: int = 0
    net_pnl: float = 0.0

    @property
    def win_rate(self) -> float:
        return self.wins / self.n if self.n else 0.0

    @property
    def expectancy(self) -> float:
        return self.net_pnl / self.n if self.n else 0.0

    def summary(self) -> str:
        if self.n == 0:
            return f"{self.label}: sin trades"
        return (
            f"{self.label}: {self.n} trades | win {self.win_rate * 100:.0f}% | "
            f"exp {self.expectancy:+.2f}/trade | PnL {self.net_pnl:+.2f}"
        )


@dataclass
class SignalReview:
    """Reporte de señal vs realidad."""

    by_confidence: list[Bucket] = field(default_factory=list)
    by_direction: list[Bucket] = field(default_factory=list)
    total: Bucket = field(default_factory=lambda: Bucket("total"))

    def calibrated(self) -> bool | None:
        """True si, a mas confianza, mejor expectancy (calibracion monotona).

        None si no hay suficientes buckets con datos para opinar.
        """
        con_datos = [b for b in self.by_confidence if b.n > 0]
        if len(con_datos) < 2:
            return None
        exps = [b.expectancy for b in con_datos]
        return all(a <= b for a, b in zip(exps, exps[1:], strict=False))


def _accumulate(bucket: Bucket, trade: Trade) -> None:
    pnl = trade.pnl_net
    if pnl is None:
        return
    bucket.n += 1
    bucket.net_pnl += pnl
    if pnl > 0:
        bucket.wins += 1


def build_signal_review(trades: list[Trade]) -> SignalReview:
    """Construye el reporte cruzando trades cerrados con su confianza/direccion."""
    review = SignalReview()

    # Buckets por confianza.
    conf_buckets = {label: Bucket(f"confianza {label}") for _, _, label in CONFIDENCE_BUCKETS}
    # Buckets por direccion.
    dir_buckets: dict[str, Bucket] = {}

    for t in trades:
        if t.pnl_net is None:
            continue
        _accumulate(review.total, t)

        # Confianza (si se guardo).
        conf = t.signal_confianza
        if conf is not None:
            for low, high, label in CONFIDENCE_BUCKETS:
                if low <= conf < high:
                    _accumulate(conf_buckets[label], t)
                    break

        # Direccion.
        d = t.direction.value
        dir_buckets.setdefault(d, Bucket(f"direccion {d}"))
        _accumulate(dir_buckets[d], t)

    review.by_confidence = list(conf_buckets.values())
    review.by_direction = list(dir_buckets.values())
    return review
