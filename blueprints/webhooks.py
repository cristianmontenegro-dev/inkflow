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


def _calcular_checksum_wompi(data: dict, secret: str) -> str:
    """Algoritmo oficial Wompi: SHA256(valores_properties + timestamp + secret)."""
    signature = data.get("signature") if isinstance(data, dict) else None
    if not isinstance(signature, dict):
        return ""
    propiedades = signature.get("properties") or []
    if not propiedades:
        return ""

    data_root = data.get("data", {}) or {}
    if not isinstance(data_root, dict):
        data_root = {}

    valores = []
    for prop in propiedades:
        val = _extraer_valor_anidado(data_root, prop)
        if val == "":
            val = _extraer_valor_anidado(data_root.get("transaction", {}) or {}, prop)
        if val == "":
            val = _extraer_valor_anidado(data, prop)
        valores.append(str(val))

    timestamp = str(data.get("timestamp", ""))
    concatenado = "".join(valores) + timestamp + secret

    logger.info(
        "DEBUG Wompi: props=%s valores=%s timestamp=%s secret_prefix=%s cadena_preview=%s",
        propiedades,
        valores,
        timestamp,
        secret[:12],
        concatenado[:120],
    )

    return hashlib.sha256(concatenado.encode("utf-8")).hexdigest()


def _validar_firma_wompi(data: dict, raw_payload: str, secret: str) -> bool:
    """Valida firma probando el algoritmo Wompi contra body checksum y header X-Event-Checksum."""
    checksum_header = (request.headers.get("X-Event-Checksum") or "").strip().lower()
    signature = data.get("signature") if isinstance(data, dict) else None
    checksum_body = ""
    if isinstance(signature, dict) and signature.get("checksum"):
        checksum_body = str(signature["checksum"]).strip().lower()

    esperado = _calcular_checksum_wompi(data, secret).lower()

    if checksum_body and esperado and hmac.compare_digest(esperado, checksum_body):
        return True
    if checksum_header and esperado and hmac.compare_digest(esperado, checksum_header):
        return True

    if checksum_header:
        timestamp_header = request.headers.get("X-Event-Timestamp", "")
        concatenado = f"{timestamp_header}{raw_payload}{secret}"
        esperado2 = hashlib.sha256(concatenado.encode("utf-8")).hexdigest().lower()
        if hmac.compare_digest(esperado2, checksum_header):
            return True

    logger.warning(
        "Firma Wompi inválida. Esperado=%s HeaderVal=%s BodyVal=%s",
        esperado[:16],
        checksum_header[:16],
        checksum_body[:16],
    )
    return False


@webhooks_bp.route("/webhook/wompi", methods=["POST"])
@csrf.exempt
def wompi_webhook():
    try:
        secret = (os.environ.get("WOMPI_EVENT_SECRET") or "").strip()
        raw_payload = request.get_data(as_text=True) or ""
        data = request.get_json(silent=True) or {}

        checksum_header = (request.headers.get("X-Event-Checksum") or "").strip()
        tiene_signature_body = (
            isinstance(data.get("signature"), dict)
            and bool(data["signature"].get("checksum"))
        )
        es_produccion = (
            not current_app.config.get("TESTING")
            and os.environ.get("FLASK_ENV") == "production"
        )

        if secret:
            if checksum_header or tiene_signature_body:
                if not _validar_firma_wompi(data, raw_payload, secret):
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

                # 1) Pago total (100%) — viene de "total_reserva_ID"
                if reference.startswith("total_reserva_"):
                    try:
                        reserva_id = int(reference.replace("total_reserva_", "", 1))
                    except ValueError:
                        return jsonify({"status": "invalid_reference"}), 400

                    reserva = db.session.get(Reserva, reserva_id)
                    if reserva:
                        changed = False
                        if not reserva.pagado:
                            reserva.pagado = True
                            changed = True
                        if not reserva.saldo_pagado:
                            reserva.saldo_pagado = True
                            changed = True
                        if changed:
                            db.session.commit()
                            logger.info(
                                "Reserva %s pagada 100%% vía webhook Wompi (total).",
                                reserva_id,
                            )

                # 2) Saldo restante (70%) — viene de "saldo_reserva_ID"
                elif reference.startswith("saldo_reserva_"):
                    try:
                        reserva_id = int(reference.replace("saldo_reserva_", "", 1))
                    except ValueError:
                        return jsonify({"status": "invalid_reference"}), 400

                    reserva = db.session.get(Reserva, reserva_id)
                    if reserva and not reserva.saldo_pagado:
                        reserva.saldo_pagado = True
                        db.session.commit()
                        logger.info(
                            "Saldo de reserva %s marcado como pagado vía webhook Wompi.",
                            reserva_id,
                        )

                # 3) Depósito (30%) — viene de "reserva_ID"
                elif reference.startswith("reserva_"):
                    try:
                        reserva_id = int(reference.split("_", 1)[1])
                    except ValueError:
                        return jsonify({"status": "invalid_reference"}), 400

                    reserva = db.session.get(Reserva, reserva_id)
                    if reserva and not reserva.pagado:
                        reserva.pagado = True
                        db.session.commit()
                        logger.info(
                            "Reserva %s marcada como pagada (depósito) vía webhook Wompi.",
                            reserva_id,
                        )

        return jsonify({"status": "success"}), 200
    except Exception as exc:
        logger.exception("Error procesando webhook de Wompi: %s", exc)
        return jsonify({"status": "error"}), 500