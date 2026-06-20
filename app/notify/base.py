"""Abstraccion de notificador.

El sistema avisa cosas importantes (abrio/cerro una posicion, hay una señal
para confirmar). A donde llega ese aviso es intercambiable: consola, Telegram,
email, lo que sea. Definimos una interfaz para no atarnos a un canal.

Por que importa en semi-automatizacion: vos no estas mirando la terminal 24/7.
La alerta es lo que te permite decidir a tiempo sin vivir pegado a la pantalla.
"""

from __future__ import annotations

from abc import ABC, abstractmethod


class Notifier(ABC):
    """Canal de notificaciones."""

    @abstractmethod
    def send(self, title: str, message: str) -> bool:
        """Envia una notificacion. Devuelve True si se envio bien.

        NUNCA debe lanzar: un fallo de notificacion no puede tumbar el bot.
        Si algo falla, devolver False y seguir.
        """
