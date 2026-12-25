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

_MISSING = object()


def _extraer_valor_anidado(data: dict, ruta: str):
    """Obtiene un valor anidado usando notación con punto; retorna _MISSING si no existe."""
    actual = data
    for parte in ruta.split("."):
        if isinstance(actual, dict) and parte in actual:
            actual = actual[parte]
        else:
            return _MISSING
    return actual


def _serializar_valor_wompi(valor) -> str:
    """Convierte valores JSON a su representación textual usada por Wompi al firmar."""
    if isinstance(valor, bool):
        return "true" if valor else "false"
    if valor is None:
        return ""
    return str(valor)


def _calcular_checksum_wompi(data: dict, secret: str) -> str:
    """Algoritmo oficial Wompi: SHA256(valores_properties + timestamp + secret)."""
    if not isinstance(data, dict) or not isinstance(secret, str):
        return ""
    secret_limpio = secret.strip()
    if not secret_limpio:
        return ""

    signature = data.get("signature")
    if not isinstance(signature, dict):
        return ""

    propiedades = signature.get("properties")
    if not isinstance(propiedades, list) or not propiedades:
        return ""
    if not all(isinstance(prop, str) and prop.strip() for prop in propiedades):
        return ""

    data_root = data.get("data")
    if not isinstance(data_root, dict):
        return ""

    timestamp = data.get("timestamp")
    if timestamp is None or isinstance(timestamp, bool) or str(timestamp).strip() == "":
        return ""

    transaction = data_root.get("transaction") if isinstance(data_root.get("transaction"), dict) else {}

    valores = []
    for prop in propiedades:
        prop_limpia = prop.strip()
        val = _extraer_valor_anidado(data_root, prop_limpia)
        if val is _MISSING and transaction:
            val = _extraer_valor_anidado(transaction, prop_limpia)
        if val is _MISSING:
            val = _extraer_valor_anidado(data, prop_limpia)
        if val is _MISSING:
            return ""
        valores.append(_serializar_valor_wompi(val))

    concatenado = "".join(valores) + str(timestamp).strip() + secret_limpio
    return hashlib.sha256(concatenado.encode("utf-8")).hexdigest()


def _validar_firma_wompi(data: dict, raw_payload: str, secret: str) -> bool:
    """Valida firma Wompi contra signature.checksum y/o header X-Event-Checksum."""
    secret_limpio = secret.strip() if isinstance(secret, str) else ""
    if not secret_limpio:
        return False

    checksum_header = (request.headers.get("X-Event-Checksum") or "").strip().lower()
    signature = data.get("signature") if isinstance(data, dict) else None
    checksum_body = ""
    if isinstance(signature, dict) and isinstance(signature.get("checksum"), str):
        checksum_body = signature["checksum"].strip().lower()

    esperado = _calcular_checksum_wompi(data, secret_limpio).lower()

    if checksum_body and esperado and hmac.compare_digest(esperado, checksum_body):
        return True
    if checksum_header and esperado and hmac.compare_digest(esperado, checksum_header):
        return True

    if checksum_header:
        timestamp_header = request.headers.get("X-Event-Timestamp", "")
        concatenado = f"{timestamp_header}{raw_payload}{secret_limpio}"
        esperado_header = hashlib.sha256(concatenado.encode("utf-8")).hexdigest().lower()
        if hmac.compare_digest(esperado_header, checksum_header):
            return True

    logger.warning(
        "Firma Wompi inválida (header_presente=%s, body_presente=%s)",
        bool(checksum_header),
        bool(checksum_body),
    )
    return False


def _parsear_id_reserva(reference: str, prefijo: str) -> int | None:
    """Extrae un ID entero positivo desde una referencia tipo 'reserva_12'."""
    sufijo = reference[len(prefijo):]
    if not sufijo.isdigit():
        return None
    reserva_id = int(sufijo)
    return reserva_id if reserva_id > 0 else None


@webhooks_bp.route("/webhook/wompi", methods=["POST"])
@csrf.exempt
def wompi_webhook():
    try:
        secret = (os.environ.get("WOMPI_EVENT_SECRET") or "").strip()
        raw_payload = request.get_data(as_text=True) or ""
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"status": "invalid_payload"}), 400

        checksum_header = (request.headers.get("X-Event-Checksum") or "").strip()
        tiene_signature_body = (
            isinstance(data.get("signature"), dict)
            and bool(str(data["signature"].get("checksum") or "").strip())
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
                logger.warning("Webhook Wompi rechazado: falta firma en producción")
                return jsonify({"status": "unauthorized"}), 401
            else:
                logger.info("Webhook Wompi recibido sin checksum en entorno local/pruebas")

        if data.get("event") == "transaction.updated":
            data_root = data.get("data")
            transaction = data_root.get("transaction") if isinstance(data_root, dict) else None
            if not isinstance(transaction, dict):
                return jsonify({"status": "invalid_payload"}), 400

            if transaction.get("status") == "APPROVED":
                reference = str(transaction.get("reference") or "").strip()

                # 1) Pago total (100%) — "total_reserva_ID"
                if reference.startswith("total_reserva_"):
                    reserva_id = _parsear_id_reserva(reference, "total_reserva_")
                    if reserva_id is None:
                        return jsonify({"status": "invalid_reference"}), 400

                    reserva = db.session.get(Reserva, reserva_id)
                    if not reserva:
                        return jsonify({"status": "success"}), 200
                    if reserva.pagado and reserva.saldo_pagado:
                        return jsonify({"status": "success", "duplicate": True}), 200

                    reserva.pagado = True
                    reserva.saldo_pagado = True
                    db.session.commit()
                    logger.info("Reserva %s pagada 100%% vía webhook Wompi.", reserva_id)

                # 2) Saldo restante (70%) — "saldo_reserva_ID"
                elif reference.startswith("saldo_reserva_"):
                    reserva_id = _parsear_id_reserva(reference, "saldo_reserva_")
                    if reserva_id is None:
                        return jsonify({"status": "invalid_reference"}), 400

                    reserva = db.session.get(Reserva, reserva_id)
                    if not reserva:
                        return jsonify({"status": "success"}), 200
                    if reserva.saldo_pagado:
                        return jsonify({"status": "success", "duplicate": True}), 200

                    reserva.saldo_pagado = True
                    db.session.commit()
                    logger.info("Saldo de reserva %s pagado vía webhook Wompi.", reserva_id)

                # 3) Depósito (30%) — "reserva_ID"
                elif reference.startswith("reserva_"):
                    reserva_id = _parsear_id_reserva(reference, "reserva_")
                    if reserva_id is None:
                        return jsonify({"status": "invalid_reference"}), 400

                    reserva = db.session.get(Reserva, reserva_id)
                    if not reserva:
                        return jsonify({"status": "success"}), 200
                    if reserva.pagado:
                        return jsonify({"status": "success", "duplicate": True}), 200

                    reserva.pagado = True
                    db.session.commit()
                    logger.info("Depósito de reserva %s pagado vía webhook Wompi.", reserva_id)

        return jsonify({"status": "success"}), 200
    except Exception:
        db.session.rollback()
        logger.exception("Error procesando webhook de Wompi")
        return jsonify({"status": "error"}), 500
