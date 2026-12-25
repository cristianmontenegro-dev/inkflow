"""Blueprint de rutas públicas (landing, reservas, perfil de cliente, reseñas y salud)."""
import re
import time
from datetime import datetime

from flask import (
    Blueprint,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from sqlalchemy import func, text
from sqlalchemy.exc import IntegrityError

from extensions import db
from models import Configuracion, Flash, Resena, Reserva, Suscriptor
from services import enviar_alerta_telegram, fecha_hoy_bogota, generar_url_wompi

publico_bp = Blueprint("publico", __name__)

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_HORA_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def _email_valido(email: str) -> bool:
    return bool(email and len(email) <= 150 and _EMAIL_RE.match(email))


def _fecha_valida(fecha: str) -> bool:
    try:
        datetime.strptime(fecha, "%Y-%m-%d")
        return True
    except ValueError:
        return False


@publico_bp.route("/")
def inicio():
    flashes = Flash.query.order_by(Flash.id.desc()).all()
    resenas = Resena.query.order_by(Resena.id.desc()).limit(3).all()
    config = Configuracion.obtener_o_crear()
    reserva_reciente = session.pop("reserva_reciente", None)
    url_wompi_reciente = ""
    if reserva_reciente and reserva_reciente.get("id"):
        reserva_obj = db.session.get(Reserva, reserva_reciente["id"])
        if reserva_obj:
            url_wompi_reciente = generar_url_wompi(reserva_obj)
    return render_template(
        "index.html",
        lista_flashes=flashes,
        lista_resenas=resenas,
        config=config,
        reserva_reciente=reserva_reciente,
        url_wompi_reciente=url_wompi_reciente,
    )


@publico_bp.route("/reservar", methods=["POST"])
def reservar():
    nombre = (request.form.get("nombre") or "").strip()
    email = (request.form.get("email") or "").strip().lower()
    telefono = (request.form.get("telefono") or "").strip()
    idea = (request.form.get("idea") or "").strip()
    fecha = (request.form.get("fecha") or "").strip()
    hora = (request.form.get("hora") or "").strip()

    if not all([nombre, email, idea, fecha, hora]):
        flash("❌ Por favor completa todos los campos obligatorios.", "error")
        return redirect(url_for("publico.inicio") + "#reservar")

    if not _email_valido(email):
        flash("❌ Ingresa un correo electrónico válido.", "error")
        return redirect(url_for("publico.inicio") + "#reservar")

    if not _fecha_valida(fecha) or not _HORA_RE.match(hora):
        flash("❌ Ingresa una fecha (AAAA-MM-DD) y hora (HH:MM) válidas.", "error")
        return redirect(url_for("publico.inicio") + "#reservar")

    try:
        precio = float(request.form.get("precio") or 0)
        deposito = float(request.form.get("deposito") or 0)
    except ValueError:
        flash("❌ Error: El presupuesto y el depósito deben ser valores numéricos.", "error")
        return redirect(url_for("publico.inicio") + "#reservar")

    if precio < 0 or deposito < 0:
        flash("❌ Error: Los montos no pueden ser negativos.", "error")
        return redirect(url_for("publico.inicio") + "#reservar")

    if precio > 0 and deposito > precio:
        flash("❌ Error: El depósito no puede ser mayor al presupuesto total.", "error")
        return redirect(url_for("publico.inicio") + "#reservar")

    if fecha < fecha_hoy_bogota():
        flash("❌ Error: No puedes reservar en el pasado.", "error")
        return redirect(url_for("publico.inicio") + "#reservar")

    duplicada = Reserva.query.filter_by(fecha=fecha, hora=hora, estado="pendiente").first()
    if duplicada:
        flash("⚠️ Ese horario ya está reservado. Por favor elige otra hora o fecha.", "error")
        return redirect(url_for("publico.inicio") + "#reservar")

    nueva_reserva = Reserva(
        nombre=nombre,
        email=email,
        idea=idea,
        fecha=fecha,
        hora=hora,
        precio=precio,
        deposito=deposito,
        telefono=telefono,
    )
    db.session.add(nueva_reserva)
    db.session.commit()

    session["reserva_reciente"] = {
        "id": nueva_reserva.id,
        "nombre": nombre,
        "fecha": fecha,
        "hora": hora,
        "deposito": deposito,
    }

    enviar_alerta_telegram(
        f"🖤 Nueva reserva en InkFlow\n"
        f"Cliente: {nombre}\n"
        f"WhatsApp: {telefono or 'No indicado'}\n"
        f"Fecha: {fecha} a las {hora}\n"
        f"Idea: {idea}\n"
        f"Depósito: ${deposito:,.0f} COP"
    )

    flash("¡Tu cita ha sido agendada! Completa el depósito para asegurar tu cupo. 🖤", "success")
    return redirect(url_for("publico.inicio") + "#reservar")


@publico_bp.route("/mi-perfil", methods=["GET", "POST"])
def mi_perfil():
    reservas_cliente = []
    total_completados = 0
    email_buscado = ""
    telefono_buscado = ""
    consulta_exitosa = False
    config = Configuracion.obtener_o_crear()

    if request.method == "POST":
        ahora = time.time()
        bloqueado_hasta = session.get("perfil_bloqueado_hasta", 0)
        if bloqueado_hasta > ahora:
            minutos = max(1, int((bloqueado_hasta - ahora + 59) // 60))
            flash(
                f"🚫 Demasiados intentos fallidos. Espera {minutos} minuto(s) antes de volver a intentar.",
                "error",
            )
            return render_template(
                "perfil.html",
                reservas=[],
                total_completados=0,
                email="",
                telefono="",
                consulta_exitosa=False,
                config=config,
            )

        email_buscado = (request.form.get("email") or "").strip().lower()
        telefono_buscado = (request.form.get("telefono") or "").strip()
        digitos_input = re.sub(r"\D", "", telefono_buscado)[-10:]

        if email_buscado and len(digitos_input) >= 7:
            candidatas = (
                Reserva.query.filter(func.lower(Reserva.email) == email_buscado)
                .order_by(Reserva.fecha.desc())
                .all()
            )
            reservas_cliente = [
                r
                for r in candidatas
                if r.telefono and re.sub(r"\D", "", r.telefono)[-10:] == digitos_input
            ]

        if reservas_cliente:
            session.pop("perfil_intentos", None)
            session.pop("perfil_bloqueado_hasta", None)
            consulta_exitosa = True
            total_completados = sum(1 for r in reservas_cliente if r.estado == "completada")
        else:
            intentos = session.get("perfil_intentos", 0) + 1
            if intentos >= 5:
                session["perfil_bloqueado_hasta"] = ahora + 600
                session["perfil_intentos"] = 0
                flash("🚫 Superaste el límite de intentos. Tu consulta queda bloqueada por 10 minutos.", "error")
            else:
                session["perfil_intentos"] = intentos
                flash("No encontramos reservas con esos datos.", "error")

    return render_template(
        "perfil.html",
        reservas=reservas_cliente,
        total_completados=total_completados,
        email=email_buscado,
        telefono=telefono_buscado,
        consulta_exitosa=consulta_exitosa,
        config=config,
    )


@publico_bp.route("/dejar-resena", methods=["GET", "POST"])
def dejar_resena():
    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        comentario = (request.form.get("comentario") or "").strip()
        try:
            estrellas = max(1, min(5, int(request.form.get("estrellas") or 5)))
        except ValueError:
            estrellas = 5

        if not _email_valido(email) or not comentario:
            flash("❌ Ingresa un correo válido y tu comentario.", "error")
            return redirect(url_for("publico.dejar_resena"))

        db.session.add(Resena(email=email, comentario=comentario, estrellas=estrellas))
        db.session.commit()
        flash("¡Gracias por tu reseña! Nos ayuda a seguir mejorando. ⭐", "success")
        return redirect(url_for("publico.inicio"))

    return render_template("resena.html")


@publico_bp.route("/suscribirse", methods=["POST"])
def suscribirse():
    email = (request.form.get("email_suscriptor") or "").strip().lower()
    if not _email_valido(email):
        flash("❌ Ingresa un correo electrónico válido.", "error")
        return redirect(url_for("publico.inicio"))

    try:
        db.session.add(Suscriptor(email=email))
        db.session.commit()
        flash("¡Estás en la lista VIP! Recibirás mis próximos drops antes que nadie. 🖤", "success")
    except IntegrityError:
        db.session.rollback()
        flash("Este correo ya está en la lista. ¡Atento a las novedades! 😉", "error")
    return redirect(url_for("publico.inicio"))


@publico_bp.route("/health")
def health():
    try:
        db.session.execute(text("SELECT 1"))
        return jsonify({"status": "ok", "database": "ok", "timezone": "America/Bogota"}), 200
    except Exception:
        return jsonify({"status": "error", "database": "unavailable"}), 503
