"""Modelos ORM de InkFlow."""
from extensions import db
from models.configuracion import Configuracion
from models.flash import Flash
from models.resena import Resena
from models.reserva import Reserva
from models.suscriptor import Suscriptor

__all__ = [
    "db",
    "Reserva",
    "Flash",
    "Resena",
    "Configuracion",
    "Suscriptor",
]
