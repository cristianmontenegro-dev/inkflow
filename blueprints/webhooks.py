"""Blueprint para recepción y verificación de Webhooks de Wompi."""
import hashlib
import hmac
import logging
import os
from flask import Blueprint, current_app, jsonify, request

from extensions import csrf, db
from models import Reserva

logger = logging.getLogger("inkflow.webhooks")
webhooks_bp = Blueprint("webhooks", __name__)


def _extraer_valor_anidado(data: dict, ruta: str):
    actual = data
    for parte in ruta.split("."):
        if isinstance(actual, dict) and parte in actual:
            actual = actual[parte]
        else:
            return ""
    return actual


def _validar_firma_wompi(data: dict, raw_payload: str, secret: str) -> bool:
    """Valida firma tanto por X-Event-Checksum (header) como por signature.checksum de Wompi."""
    checksum_header = (request.headers.get("X-Event-Checksum") or "").strip()
    timestamp_header = request.headers.get("X-Event-Timestamp", "")

    if checksum_header:
        concatenado = f"{timestamp_header}{raw_payload}{secret}"
        esperado = hashlib.sha256(concatenado.encode("utf-8")).hexdigest()
        return hmac.compare_digest(esperado.lower(), checksum_header.lower())

    signature = data.get("signature") if isinstance(data, dict) else None
    if isinstance(signature, dict) and signature.get("checksum"):
        propiedades = signature.get("properties") or []
        valores = "".join(str(_extraer_valor_anidado(data.get("data", {}), p)) for p in propiedades)
        timestamp = str(data.get("timestamp", ""))
        concatenado = f"{valores}{timestamp}{secret}"
        esperado = hashlib.sha256(concatenado.encode("utf-8")).hexdigest()
        return hmac.compare_digest(esperado.lower(), str(signature["checksum"]).lower())

    return False


@webhooks_bp.route("/webhook/wompi", methods=["POST"])
@csrf.exempt
def wompi_webhook():
    try:
        secret = (os.environ.get("WOMPI_EVENT_SECRET") or "").strip()
        raw_payload = request.get_data(as_text=True) or ""
        data = request.get_json(silent=True) or {}

        checksum_header = (request.headers.get("X-Event-Checksum") or "").strip()
        tiene_signature_body = isinstance(data.get("signature"), dict) and bool(data["signature"].get("checksum"))
        es_produccion = not current_app.config.get("TESTING") and os.environ.get("FLASK_ENV") == "production"

        if secret:
            if checksum_header or tiene_signature_body:
                if not _validar_firma_wompi(data, raw_payload, secret):
                    logger.warning("Firma de Webhook Wompi inválida")
                    return jsonify({"status": "unauthorized"}), 401
            elif es_produccion:
                logger.warning("Webhook Wompi sin firma en producción")
                return jsonify({"status": "unauthorized"}), 401
            else:
                logger.info("Webhook Wompi recibido sin checksum en entorno local/pruebas")

        if data.get("event") == "transaction.updated":
            transaction = data.get("data", {}).get("transaction", {})
            if transaction.get("status") == "APPROVED":
                reference = str(transaction.get("reference") or "")
                if reference.startswith("reserva_"):
                    try:
                        reserva_id = int(reference.split("_", 1)[1])
                    except ValueError:
                        return jsonify({"status": "invalid_reference"}), 400

                    reserva = db.session.get(Reserva, reserva_id)
                    if reserva and not reserva.pagado:
                        reserva.pagado = True
                        db.session.commit()
                        logger.info("Reserva %s marcada como pagada vía webhook Wompi.", reserva_id)

        return jsonify({"status": "success"}), 200
    except Exception as exc:
        logger.exception("Error procesando webhook de Wompi: %s", exc)
        return jsonify({"status": "error"}), 500
