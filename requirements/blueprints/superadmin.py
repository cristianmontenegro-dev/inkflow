"""Blueprint de superadministrador del SaaS (preparado para Fase 2 y 5)."""
from flask import Blueprint, abort, jsonify, session

superadmin_bp = Blueprint("superadmin", __name__, url_prefix="/superadmin")


@superadmin_bp.route("/")
def inicio_superadmin():
    if not session.get("logged_in"):
        abort(403)
    return jsonify({"modulo": "superadmin", "estado": "disponible_en_fase_2"}), 200
