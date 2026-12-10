"""Blueprint de suscripciones, facturación SaaS y pasarela de pagos."""
import os
from flask import Blueprint, jsonify, redirect, url_for, session, flash, request
from extensions import db
from models import Reserva

billing_bp = Blueprint("billing", __name__, url_prefix="/billing")


def generar_url_wompi(reserva):
    """
    Genera el link de pago dinámico de Wompi para una reserva específica.
    Este link incluye la referencia 'reserva_ID' que el Webhook usará para actualizar el estado.
    """
    public_key = os.environ.get('WOMPI_PUBLIC_KEY', '')
    if not public_key:
        return ""
        
    # Wompi usa centavos para el monto
    monto_centavos = int((reserva.deposito or 0) * 100)
    
    # La referencia es vital para el Webhook
    referencia = f"reserva_{reserva.id}"
    
    # Construimos el link dinámico
    url = f"https://checkout.wompi.co/p/?public-key={public_key}&currency=COP&amount-in-cents={monto_centavos}&reference={referencia}"
    return url


@billing_bp.route("/estado")
def estado():
    return jsonify({"modulo": "billing", "estado": "activo", "pasarela": "Wompi"}), 200


@billing_bp.route("/pagar/<int:id>")
def pagar(id):
    """
    Ruta opcional por si el cliente quiere pagar directamente desde la app,
    sin pasar por WhatsApp. Lo redirige a Wompi con la referencia correcta.
    """
    reserva = Reserva.query.get_or_404(id)
    url_wompi = generar_url_wompi(reserva)
    
    if not url_wompi:
        flash("⚠️ La pasarela de pago no está configurada aún.", "error")
        return redirect(url_for('publico.inicio'))
        
    return redirect(url_wompi)