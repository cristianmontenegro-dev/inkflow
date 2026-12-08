from flask import Blueprint, request, jsonify, current_app
from extensions import db
from models import Reserva
import logging
import hashlib
import hmac
import os

webhooks_bp = Blueprint('webhooks', __name__)

@webhooks_bp.route('/webhook/wompi', methods=['POST'])
def wompi_webhook():
    try:
        # 1. Obtener la firma que envía Wompi
        checksum = request.headers.get('X-Event-Checksum')
        timestamp = request.headers.get('X-Event-Timestamp', '')
        secret = os.environ.get('WOMPI_EVENT_SECRET', '')
        
        if not checksum or not secret:
            logging.warning("Webhook sin checksum o sin secreto")
            return jsonify({"status": "error"}), 400

        # 2. Validar la firma (Seguridad)
        payload = request.get_data(as_text=True)
        concatenated = f"{timestamp}{payload}{secret}"
        expected_signature = hashlib.sha256(concatenated.encode()).hexdigest()
        
        if not hmac.compare_digest(expected_signature, checksum):
            logging.warning("Firma de Webhook inválida")
            return jsonify({"status": "unauthorized"}), 401

        # 3. Procesar el evento
        data = request.json
        logging.info(f"Webhook validado recibido: {data}")
        
        if data and data.get('event') == 'transaction.updated':
            transaction = data.get('data', {}).get('transaction', {})
            status = transaction.get('status')
            
            if status == 'APPROVED':
                reference = transaction.get('reference') # Ej: "reserva_15"
                
                if reference and reference.startswith('reserva_'):
                    reserva_id = int(reference.split('_')[1])
                    reserva = Reserva.query.get(reserva_id)
                    
                    if reserva:
                        reserva.pagado = True
                        db.session.commit()
                        logging.info(f"✅ Reserva {reserva_id} pagada automáticamente.")
                        
        return jsonify({"status": "success"}), 200
    except Exception as e:
        logging.error(f"Error en webhook: {e}")
        return jsonify({"status": "error"}), 500