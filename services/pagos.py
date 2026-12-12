"""Servicios relacionados con métodos de pago y cobros por WhatsApp."""
import os
import hashlib  # <-- IMPORTANTE: Para generar la firma SHA-256
from urllib.parse import quote
from models import Reserva

def limpiar_telefono_wa(telefono: str | None) -> str:
    """Limpia el número de teléfono para que WhatsApp lo acepte (solo dígitos)."""
    if not telefono:
        return ""
    return "".join(c for c in str(telefono) if c.isdigit())

def generar_firma_integridad(referencia: str, monto_centavos: int, moneda: str = "COP") -> str:
    """
    Genera la firma SHA-256 requerida por Wompi para el Checkout Web.
    Wompi pide concatenar: referencia + monto_centavos + moneda + secreto_integridad
    """
    integrity_secret = os.environ.get('WOMPI_INTEGRITY_SECRET', '')
    if not integrity_secret:
        return ""
    
    cadena_a_firmar = f"{referencia}{monto_centavos}{moneda}{integrity_secret}"
    firma = hashlib.sha256(cadena_a_firmar.encode('utf-8')).hexdigest()
    return firma

def generar_url_wompi(reserva) -> str:
    """
    Genera el link de pago dinámico de Wompi para una reserva específica.
    Este link incluye la referencia 'reserva_ID' y la firma de seguridad.
    """
    public_key = os.environ.get('WOMPI_PUBLIC_KEY', '')
    if not public_key:
        return ""
        
    monto_centavos = int((reserva.deposito or 0) * 100)
    referencia = f"reserva_{reserva.id}"
    
    # Generamos la firma de integridad
    firma = generar_firma_integridad(referencia, monto_centavos)
    
    url = f"https://checkout.wompi.co/p/?public-key={public_key}&currency=COP&amount-in-cents={monto_centavos}&reference={referencia}"
    
    # Si tenemos la firma, la agregamos a la URL (Ojo: el nombre del parámetro es signature:integrity)
    if firma:
        url += f"&signature:integrity={firma}"
        
    return url

def tiene_metodo_pago(config) -> bool:
    """Verifica si el tatuador configuró al menos un método de pago."""
    if not config:
        return False
    # Revisa si tiene nequi, daviplata o link de pago configurado
    tiene_nequi = config[7] if hasattr(config, '__getitem__') and len(config) > 7 else False
    tiene_daviplata = config[8] if hasattr(config, '__getitem__') and len(config) > 8 else False
    tiene_link = config[6] if hasattr(config, '__getitem__') and len(config) > 6 else False
    return bool(tiene_nequi or tiene_daviplata or tiene_link)

def mensaje_cobro_wa(reserva, config) -> str:
    """
    Arma el mensaje de texto con los datos del cobro para enviar por WhatsApp.
    """
    # Generamos el link dinámico de Wompi (o usamos el fijo como respaldo si falla)
    url_wompi = generar_url_wompi(reserva) or (config[6] if config and len(config) > 6 else "")
    
    deposito = f"${reserva.deposito:,.0f} COP" if reserva.deposito else "el depósito"
    
    mensaje = f"Hola {reserva.nombre}, soy {config[1]}.\n"
    mensaje += f"Para confirmar tu cita del {reserva.fecha} a las {reserva.hora}, por favor abona {deposito}:\n\n"
    
    if config and len(config) > 7 and config[7]:
        titular = config[9] if len(config) > 9 and config[9] else ""
        mensaje += f"• Nequi: {config[7]}"
        if titular:
            mensaje += f" (Titular: {titular})"
        mensaje += "\n"
        
    if config and len(config) > 8 and config[8]:
        mensaje += f"• Daviplata: {config[8]}\n"
        
    if url_wompi:
        mensaje += f"• Link de pago (Tarjeta/PSE): {url_wompi}\n"
        
    mensaje += "\nCuando realices el pago, envíame el comprobante por aquí para confirmar tu cupo. 🖤"
    return mensaje

def link_whatsapp_pago(reserva, config) -> str:
    """Genera el link completo de WhatsApp con el mensaje de cobro armado."""
    telefono = limpiar_telefono_wa(reserva.telefono if hasattr(reserva, 'telefono') else None)
    mensaje = mensaje_cobro_wa(reserva, config)
    
    # Codificamos el mensaje para que sea seguro en la URL
    mensaje_codificado = quote(mensaje)
    
    if telefono:
        return f"https://api.whatsapp.com/send?phone=57{telefono}&text={mensaje_codificado}"
    else:
        return f"https://api.whatsapp.com/send?text={mensaje_codificado}"