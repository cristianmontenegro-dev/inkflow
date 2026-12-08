"""Blueprint de suscripciones y facturación SaaS (preparado para Fase 5)."""
from flask import Blueprint, jsonify

billing_bp = Blueprint("billing", __name__, url_prefix="/billing")


@billing_bp.route("/estado")
def estado():
    return jsonify({"modulo": "billing", "estado": "disponible_en_fase_5"}), 200

