"""Lógica de métodos de pago locales (Nequi, Daviplata, link) y cobro por WhatsApp."""
import re
from urllib.parse import quote


def limpiar_telefono_wa(telefono: str | None) -> str:
    digitos = re.sub(r"\D", "", telefono or "")
    if not digitos:
        return ""
    if len(digitos) == 10 and digitos.startswith("3"):
        return "57" + digitos
    return digitos


def tiene_metodo_pago(config) -> bool:
    if not config:
        return False
    link = (config[6] or "").strip() if len(config) > 6 else ""
    nequi = (config[7] or "").strip() if len(config) > 7 else ""
    daviplata = (config[8] or "").strip() if len(config) > 8 else ""
    return bool(link or nequi or daviplata)


def mensaje_cobro_wa(reserva, config) -> str:
    nombre = (reserva[1] or "").strip()
    artista = (config[1] or "").strip()
    fecha = reserva[4] or ""
    hora = reserva[5] or ""
    deposito = float(reserva[7] or 0)
    link_pago = (config[6] or "").strip() if len(config) > 6 else ""
    nequi = (config[7] or "").strip() if len(config) > 7 else ""
    daviplata = (config[8] or "").strip() if len(config) > 8 else ""
    titular = (config[9] or "").strip() if len(config) > 9 else ""

    partes = [
        f"Hola {nombre}, soy {artista}.",
        f"Para confirmar tu cita del {fecha} a las {hora}, por favor abona el depósito de ${deposito:,.0f} COP:",
    ]
    if nequi:
        titular_txt = f" (Titular: {titular})" if titular else ""
        partes.append(f"• Nequi: {nequi}{titular_txt}")
    if daviplata:
        partes.append(f"• Daviplata / Llave: {daviplata}")
    if link_pago:
        partes.append(f"• Link de pago (Tarjeta/PSE): {link_pago}")
    partes.append("Cuando realices el pago, envíame el comprobante por aquí para confirmar tu cupo. 🖤")
    return "\n".join(partes)


def link_whatsapp_pago(reserva, config) -> str:
    tel = limpiar_telefono_wa(reserva[10] if len(reserva) > 10 else "")
    texto = quote(mensaje_cobro_wa(reserva, config), safe="")
    if tel:
        return f"https://wa.me/{tel}?text={texto}"
    return f"https://wa.me/?text={texto}"
