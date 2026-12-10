"""Modelo de Flashes (Galería)."""
from extensions import db
from models.base import TupleCompatMixin


class Flash(TupleCompatMixin, db.Model):
    __tablename__ = "flashes"
    _column_order = ("id", "titulo", "imagen")

    id = db.Column(db.Integer, primary_key=True)
    titulo = db.Column(db.String(150), nullable=False)
    imagen = db.Column(db.String(500), nullable=False)

    def to_dict(self) -> dict:
        return {col: getattr(self, col) for col in self._column_order}
