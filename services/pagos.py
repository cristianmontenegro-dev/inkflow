"""Servicios relacionados con métodos de pago, firma Wompi y cobros por WhatsApp."""
import hashlib
import os
import re
from urllib.parse import quote


# ==========================================
# UTILIDADES
# ==========================================
def limpiar_telefono_wa(telefono: str | None) -> str:
    """Limpia el número y le agrega el código de Colombia (57) si es necesario."""
    digitos = re.sub(r"\D", "", telefono or "")
    if not digitos:
        return ""
    if len(digitos) == 10 and digitos.startswith("3"):
        return "57" + digitos
    return digitos


def _attr(obj, nombre: str, indice: int, default=""):
    """Acceso seguro a atributos ORM con fallback por índice (tuplas)."""
    if obj is None:
        return default
    if hasattr(obj, nombre):
        val = getattr(obj, nombre)
        return default if val is None else val
    try:
        val = obj[indice]
        return default if val is None else val
    except (IndexError, KeyError, TypeError):
        return default


# ==========================================
# FIRMA WOMPI
# ==========================================
def generar_firma_integridad(referencia: str, monto_centavos: int, moneda: str = "COP") -> str:
    """Genera la firma SHA-256 requerida por Wompi."""
    integrity_secret = (os.environ.get("WOMPI_INTEGRITY_SECRET") or "").strip()
    if not integrity_secret:
        return ""
    cadena_a_firmar = f"{referencia}{monto_centavos}{moneda}{integrity_secret}"
    return hashlib.sha256(cadena_a_firmar.encode("utf-8")).hexdigest()


# ==========================================
# LINKS WOMPI (depósito / saldo / total)
# ==========================================
def generar_url_wompi(reserva) -> str:
    """Link Wompi para cobrar el DEPÓSITO."""
    public_key = (os.environ.get("WOMPI_PUBLIC_KEY") or "").strip()
    if not public_key or not reserva or not getattr(reserva, "id", None):
        return ""

    monto_centavos = int(round(float(getattr(reserva, "deposito", 0) or 0) * 100))
    if monto_centavos <= 0:
        return ""

    referencia = f"reserva_{reserva.id}"
    firma = generar_firma_integridad(referencia, monto_centavos, "COP")

    url = (
        f"https://checkout.wompi.co/p/?public-key={public_key}"
        f"&currency=COP&amount-in-cents={monto_centavos}&reference={referencia}"
    )
    if firma:
        url += f"&signature:integrity={firma}"
    return url


def generar_url_wompi_saldo(reserva) -> str:
    """Link Wompi para cobrar el SALDO restante (precio - depósito)."""
    public_key = (os.environ.get("WOMPI_PUBLIC_KEY") or "").strip()
    if not public_key or not reserva or not getattr(reserva, "id", None):
        return ""

    precio = float(getattr(reserva, "precio", 0) or 0)
    deposito = float(getattr(reserva, "deposito", 0) or 0)
    saldo = precio - deposito
    if saldo <= 0:
        return ""

    monto_centavos = int(round(saldo * 100))
    referencia = f"saldo_reserva_{reserva.id}"
    firma = generar_firma_integridad(referencia, monto_centavos, "COP")

    url = (
        f"https://checkout.wompi.co/p/?public-key={public_key}"
        f"&currency=COP&amount-in-cents={monto_centavos}&reference={referencia}"
    )
    if firma:
        url += f"&signature:integrity={firma}"
    return url


def generar_url_wompi_total(reserva) -> str:
    """Link Wompi para cobrar el 100% (precio total)."""
    public_key = (os.environ.get("WOMPI_PUBLIC_KEY") or "").strip()
    if not public_key or not reserva or not getattr(reserva, "id", None):
        return ""

    precio = float(getattr(reserva, "precio", 0) or 0)
    if precio <= 0:
        return ""

    monto_centavos = int(round(precio * 100))
    referencia = f"total_reserva_{reserva.id}"
    firma = generar_firma_integridad(referencia, monto_centavos, "COP")

    url = (
        f"https://checkout.wompi.co/p/?public-key={public_key}"
        f"&currency=COP&amount-in-cents={monto_centavos}&reference={referencia}"
    )
    if firma:
        url += f"&signature:integrity={firma}"
    return url


# ==========================================
# MÉTODO DE PAGO
# ==========================================
def tiene_metodo_pago(config) -> bool:
    """Verifica si el tatuador configuró al menos un método de pago."""
    if not config:
        return False
    nequi = str(_attr(config, "nequi", 7, "")).strip()
    daviplata = str(_attr(config, "daviplata", 8, "")).strip()
    link = str(_attr(config, "link_pago", 6, "")).strip()
    public_key = (os.environ.get("WOMPI_PUBLIC_KEY") or "").strip()
    return bool(nequi or daviplata or link or public_key)


# ==========================================
# WHATSAPP — COBRO DE DEPÓSITO
# ==========================================
def mensaje_cobro_wa(reserva, config) -> str:
    url_wompi = generar_url_wompi(reserva) or str(_attr(config, "link_pago", 6, "")).strip()
    deposito_num = float(_attr(reserva, "deposito", 7, 0) or 0)
    deposito_txt = f"${deposito_num:,.0f} COP" if deposito_num > 0 else "el depósito"
    nombre_cliente = str(_attr(reserva, "nombre", 1, "")).strip()
    nombre_artista = str(_attr(config, "nombre_artista", 1, "")).strip()
    fecha = str(_attr(reserva, "fecha", 4, "")).strip()
    hora = str(_attr(reserva, "hora", 5, "")).strip()
    nequi = str(_attr(config, "nequi", 7, "")).strip()
    daviplata = str(_attr(config, "daviplata", 8, "")).strip()
    titular = str(_attr(config, "titular_pago", 9, "")).strip()

    partes = [
        f"Hola {nombre_cliente}, soy {nombre_artista}.",
        f"Para confirmar tu cita del {fecha} a las {hora}, por favor abona {deposito_txt}:",
    ]
    if nequi:
        titular_txt = f" (Titular: {titular})" if titular else ""
        partes.append(f"• Nequi: {nequi}{titular_txt}")
    if daviplata:
        partes.append(f"• Daviplata / Llave: {daviplata}")
    if url_wompi:
        partes.append(f"• Link de pago (Tarjeta/PSE): {url_wompi}")

    partes.append("Cuando realices el pago, envíame el comprobante por aquí para confirmar tu cupo. 🖤")
    return "\n".join(partes)


def link_whatsapp_pago(reserva, config) -> str:
    tel = limpiar_telefono_wa(_attr(reserva, "telefono", 10, ""))
    texto = quote(mensaje_cobro_wa(reserva, config), safe="")
    if tel:
        return f"https://api.whatsapp.com/send?phone={tel}&text={texto}"
    return f"https://api.whatsapp.com/send?text={texto}"


# ==========================================
# WHATSAPP — COBRO DE SALDO
# ==========================================
def mensaje_cobro_saldo_wa(reserva, config) -> str:
    url_wompi = generar_url_wompi_saldo(reserva)
    if not url_wompi:
        return ""
    precio = float(_attr(reserva, "precio", 6, 0) or 0)
    deposito = float(_attr(reserva, "deposito", 7, 0) or 0)
    saldo = precio - deposito
    nombre_cliente = str(_attr(reserva, "nombre", 1, "")).strip()
    nombre_artista = str(_attr(config, "nombre_artista", 1, "")).strip()
    fecha = str(_attr(reserva, "fecha", 4, "")).strip()
    hora = str(_attr(reserva, "hora", 5, "")).strip()
    nequi = str(_attr(config, "nequi", 7, "")).strip()
    titular = str(_attr(config, "titular_pago", 9, "")).strip()

    partes = [
        f"Hola {nombre_cliente}, soy {nombre_artista}.",
        f"Tu cita es el {fecha} a las {hora}. El saldo pendiente es ${saldo:,.0f} COP.",
        f"• Link de pago (Tarjeta/PSE): {url_wompi}",
    ]
    if nequi:
        titular_txt = f" (Titular: {titular})" if titular else ""
        partes.append(f"• Nequi: {nequi}{titular_txt}")

    partes.append("Cuando realices el pago, envíame el comprobante por aquí. 🖤")
    return "\n".join(partes)


def link_whatsapp_saldo(reserva, config) -> str:
    mensaje = mensaje_cobro_saldo_wa(reserva, config)
    if not mensaje:
        return ""
    tel = limpiar_telefono_wa(_attr(reserva, "telefono", 10, ""))
    texto = quote(mensaje, safe="")
    if tel:
        return f"https://api.whatsapp.com/send?phone={tel}&text={texto}"
    return f"https://api.whatsapp.com/send?text={texto}"


# ==========================================
# WHATSAPP — COBRO TOTAL (100%)
# ==========================================
def mensaje_cobro_total_wa(reserva, config) -> str:
    url_wompi = generar_url_wompi_total(reserva)
    if not url_wompi:
        return ""

    precio = float(_attr(reserva, "precio", 6, 0) or 0)
    nombre_cliente = str(_attr(reserva, "nombre", 1, "")).strip()
    nombre_artista = str(_attr(config, "nombre_artista", 1, "")).strip()
    fecha = str(_attr(reserva, "fecha", 4, "")).strip()
    hora = str(_attr(reserva, "hora", 5, "")).strip()
    nequi = str(_attr(config, "nequi", 7, "")).strip()
    titular = str(_attr(config, "titular_pago", 9, "")).strip()

    partes = [
        f"Hola {nombre_cliente}, soy {nombre_artista}.",
        f"Puedes pagar el 100% de tu cita del {fecha} a las {hora}: ${precio:,.0f} COP.",
        f"• Link de pago (Tarjeta/PSE): {url_wompi}",
    ]
    if nequi:
        titular_txt = f" (Titular: {titular})" if titular else ""
        partes.append(f"• Nequi: {nequi}{titular_txt}")

    partes.append("Cuando realices el pago, envíame el comprobante por aquí. 🖤")
    return "\n".join(partes)


def link_whatsapp_total(reserva, config) -> str:
    mensaje = mensaje_cobro_total_wa(reserva, config)
    if not mensaje:
        return ""
    tel = limpiar_telefono_wa(_attr(reserva, "telefono", 10, ""))
    texto = quote(mensaje, safe="")
    if tel:
        return f"https://api.whatsapp.com/send?phone={tel}&text={texto}"
    return f"https://api.whatsapp.com/send?text={texto}"