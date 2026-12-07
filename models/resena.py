"""Modelo de Reseñas."""
from extensions import db
from models.base import TupleCompatMixin


class Resena(TupleCompatMixin, db.Model):
    __tablename__ = "resenas"
    _column_order = ("id", "email", "comentario", "estrellas")

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(150), nullable=False)
    comentario = db.Column(db.Text, nullable=False)
    estrellas = db.Column(db.Integer, nullable=False)

    def to_dict(self) -> dict:
        return {col: getattr(self, col) for col in self._column_order}
