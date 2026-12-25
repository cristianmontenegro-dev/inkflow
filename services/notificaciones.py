"""Servicio de notificaciones (Telegram)."""
import logging
import os

import requests

logger = logging.getLogger("inkflow.notificaciones")


def enviar_alerta_telegram(mensaje: str) -> bool:
    token = (os.environ.get("TELEGRAM_TOKEN") or "").strip()
    chat_id = (os.environ.get("TELEGRAM_CHAT_ID") or "").strip()
    if not token or not chat_id:
        return False
    try:
        resp = requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": mensaje},
            timeout=5,
        )
        return resp.ok
    except Exception as exc:
        logger.warning("No se pudo enviar alerta a Telegram: %s", exc)
        return False
