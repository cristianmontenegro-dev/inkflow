"""Blueprint de suscripciones, facturación SaaS y pasarela de pagos."""
from flask import Blueprint, flash, jsonify, redirect, url_for

from extensions import db
from models import Reserva
from services.pagos import generar_url_wompi

billing_bp = Blueprint("billing", __name__, url_prefix="/billing")


@billing_bp.route("/estado")
def estado():
    return jsonify({"modulo": "billing", "estado": "activo", "pasarela": "Wompi"}), 200


@billing_bp.route("/pagar/<int:id>")
def pagar(id):
    """Redirige al checkout de Wompi con la referencia y firma de integridad."""
    reserva = db.get_or_404(Reserva, id)
    url_wompi = generar_url_wompi(reserva)

    if not url_wompi:
        flash("⚠️ La pasarela de pago no está configurada aún.", "error")
        return redirect(url_for("publico.inicio"))

    return redirect(url_wompi)
