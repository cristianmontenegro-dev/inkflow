"""Modelo de Configuración del estudio/artista."""
from extensions import db
from models.base import TupleCompatMixin


class Configuracion(TupleCompatMixin, db.Model):
    __tablename__ = "configuracion"
    _column_order = (
        "id",
        "nombre_artista",
        "biografia",
        "instagram",
        "whatsapp",
        "titulo_principal",
        "link_pago",
        "nequi",
        "daviplata",
        "titular_pago",
    )

    id = db.Column(db.Integer, primary_key=True)
    nombre_artista = db.Column(db.String(150), default="Cristian Rojas", nullable=False)
    biografia = db.Column(
        db.Text,
        default="Tatuador independiente construyendo arte con disciplina.",
        nullable=False,
    )
    instagram = db.Column(db.String(120), default="cristian_rojas328", nullable=False)
    whatsapp = db.Column(db.String(30), default="573219341966", nullable=False)
    titulo_principal = db.Column(
        db.String(250),
        default="Del primer trazo a tu primer cliente.",
        nullable=False,
    )
    link_pago = db.Column(db.String(500), default="", nullable=False)
    nequi = db.Column(db.String(40), default="", nullable=False)
    daviplata = db.Column(db.String(60), default="", nullable=False)
    titular_pago = db.Column(db.String(150), default="", nullable=False)

    @classmethod
    def obtener_o_crear(cls) -> "Configuracion":
        config = cls.query.filter_by(id=1).first() or cls.query.first()
        if not config:
            config = cls(
                nombre_artista="Cristian Rojas",
                biografia="Tatuador independiente construyendo arte con disciplina.",
                instagram="cristian_rojas328",
                whatsapp="573219341966",
                titulo_principal="Del primer trazo a tu primer cliente.",
            )
            db.session.add(config)
            db.session.commit()
        return config

    def to_dict(self) -> dict:
        return {col: getattr(self, col) for col in self._column_order}
