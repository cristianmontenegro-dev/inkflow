"""Modelo de Suscriptores VIP."""
from extensions import db
from models.base import TupleCompatMixin


class Suscriptor(TupleCompatMixin, db.Model):
    __tablename__ = "suscriptores"
    _column_order = ("id", "email")

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(150), unique=True, nullable=False)

    def to_dict(self) -> dict:
        return {col: getattr(self, col) for col in self._column_order}
