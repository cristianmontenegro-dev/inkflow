"""Modelo de Reservas."""
from extensions import db
from models.base import TupleCompatMixin


class Reserva(TupleCompatMixin, db.Model):
    __tablename__ = "reservas"
    _column_order = (
        "id",
        "nombre",
        "email",
        "idea",
        "fecha",
        "hora",
        "precio",
        "deposito",
        "pagado",
        "estado",
        "telefono",
        "saldo_pagado",  # <-- NUEVO (al final para no romper índices existentes)
    )

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(150), nullable=False, index=True)
    idea = db.Column(db.String(500), nullable=False)
    fecha = db.Column(db.String(10), nullable=False, index=True)
    hora = db.Column(db.String(8), nullable=False)
    precio = db.Column(db.Float, default=0.0, nullable=False)
    deposito = db.Column(db.Float, default=0.0, nullable=False)
    pagado = db.Column(db.Boolean, default=False, nullable=False)
    estado = db.Column(db.String(30), default="pendiente", nullable=False, index=True)
    telefono = db.Column(db.String(30), default="", nullable=False)
    saldo_pagado = db.Column(db.Boolean, default=False, nullable=False)  # <-- NUEVO

    def to_dict(self) -> dict:
        return {col: getattr(self, col) for col in self._column_order}