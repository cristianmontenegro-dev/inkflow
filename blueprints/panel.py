"""Blueprint del panel privado del tatuador."""
import csv
import io
import re
from datetime import datetime
from functools import wraps
from urllib.parse import urlparse

from flask import (
    Blueprint,
    Response,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from sqlalchemy import func, or_

from extensions import db
from models import Configuracion, Flash, Reserva, Suscriptor
from services import subir_imagen_flash

panel_bp = Blueprint("panel", __name__)

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_HORA_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def _normalizar_url_pago(raw_url: str) -> str | None:
    """Valida que el enlace use únicamente http/https; devuelve None si el esquema es inseguro."""
    url = (raw_url or "").strip()
    if not url:
        return ""
    parsed = urlparse(url)
    if parsed.scheme:
        if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
            return None
        return url
    candidata = "https://" + url
    parsed_cand = urlparse(candidata)
    if not parsed_cand.netloc or "." not in parsed_cand.netloc:
        return None
    return candidata


def admin_requerido(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("logged_in"):
            return redirect(url_for("auth.login"))
        return fn(*args, **kwargs)

    return wrapper


@panel_bp.route("/admin")
@admin_requerido
def admin():
    fecha_filtro = (request.args.get("fecha") or "").strip()
    busqueda = (request.args.get("q") or "").strip()

    query = Reserva.query.filter(Reserva.estado == "pendiente")
    if fecha_filtro:
        query = query.filter(Reserva.fecha == fecha_filtro)
    if busqueda:
        patron = f"%{busqueda.lower()}%"
        query = query.filter(
            or_(
                func.lower(Reserva.nombre).like(patron),
                func.lower(Reserva.email).like(patron),
                func.lower(Reserva.idea).like(patron),
                Reserva.telefono.like(f"%{busqueda}%"),
            )
        )
    reservas = query.order_by(Reserva.fecha.asc(), Reserva.hora.asc()).all()

    total_pendientes = Reserva.query.filter_by(estado="pendiente").count()
    total_completadas = Reserva.query.filter_by(estado="completada").count()
    ingresos_totales = (
        db.session.query(func.coalesce(func.sum(Reserva.precio), 0.0))
        .filter(Reserva.estado == "completada")
        .scalar()
        or 0.0
    )
    total_vip = Suscriptor.query.count()
    flashes = Flash.query.order_by(Flash.id.desc()).all()

    datos_grafico = (
        db.session.query(Reserva.fecha, func.sum(Reserva.precio))
        .filter(Reserva.estado == "completada")
        .group_by(Reserva.fecha)
        .order_by(Reserva.fecha.asc())
        .limit(7)
        .all()
    )
    fechas_grafico = [fila[0] for fila in datos_grafico]
    precios_grafico = [float(fila[1] or 0) for fila in datos_grafico]
    config = Configuracion.obtener_o_crear()

    return render_template(
        "admin.html",
        lista_reservas=reservas,
        lista_flashes=flashes,
        fecha_filtro=fecha_filtro,
        busqueda=busqueda,
        total_pendientes=total_pendientes,
        total_completadas=total_completadas,
        ingresos_totales=ingresos_totales,
        total_vip=total_vip,
        fechas_grafico=fechas_grafico,
        precios_grafico=precios_grafico,
        config=config,
    )


@panel_bp.route("/completar/<int:id>", methods=["POST"])
@admin_requerido
def completar(id):
    reserva = db.session.get(Reserva, id)
    if not reserva:
        flash("❌ La reserva no existe o fue eliminada.", "error")
        return redirect(url_for("panel.admin"))
    reserva.estado = "completada"
    db.session.commit()
    flash("¡Tatuaje marcado como completado! ✅", "success")
    return redirect(url_for("panel.admin"))


@panel_bp.route("/pagar_deposito/<int:id>", methods=["POST"])
@admin_requerido
def pagar_deposito(id):
    reserva = db.session.get(Reserva, id)
    if not reserva:
        flash("❌ La reserva no existe o fue eliminada.", "error")
        return redirect(url_for("panel.admin"))
    reserva.pagado = True
    db.session.commit()
    flash("¡Depósito confirmado! El cliente ya dejó el abono. 💸", "success")
    return redirect(url_for("panel.admin"))


@panel_bp.route("/historial")
@admin_requerido
def historial():
    completadas = Reserva.query.filter_by(estado="completada").order_by(Reserva.fecha.desc()).all()
    return render_template("historial.html", lista_completadas=completadas)


@panel_bp.route("/borrar/<int:id>", methods=["POST"])
@admin_requerido
def borrar(id):
    reserva = db.session.get(Reserva, id)
    if not reserva:
        flash("❌ La reserva no existe o fue eliminada.", "error")
        return redirect(url_for("panel.admin"))
    db.session.delete(reserva)
    db.session.commit()
    flash("Reserva eliminada. 🗑️", "success")
    return redirect(url_for("panel.admin"))


@panel_bp.route("/editar/<int:id>", methods=["GET", "POST"])
@admin_requerido
def editar(id):
    reserva = db.session.get(Reserva, id)
    if not reserva:
        flash("❌ La reserva no existe o fue eliminada.", "error")
        return redirect(url_for("panel.admin"))

    if request.method == "POST":
        nombre = (request.form.get("nombre") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        telefono = (request.form.get("telefono") or "").strip()
        idea = (request.form.get("idea") or "").strip()
        fecha = (request.form.get("fecha") or "").strip()
        hora = (request.form.get("hora") or "").strip()

        if not all([nombre, email, idea, fecha, hora]):
            flash("❌ Todos los campos obligatorios deben estar completos.", "error")
            return redirect(url_for("panel.editar", id=id))
        if len(email) > 150 or not _EMAIL_RE.match(email):
            flash("❌ Ingresa un correo electrónico válido.", "error")
            return redirect(url_for("panel.editar", id=id))
        try:
            datetime.strptime(fecha, "%Y-%m-%d")
        except ValueError:
            flash("❌ Ingresa una fecha válida (AAAA-MM-DD).", "error")
            return redirect(url_for("panel.editar", id=id))
        if not _HORA_RE.match(hora):
            flash("❌ Ingresa una hora válida (HH:MM).", "error")
            return redirect(url_for("panel.editar", id=id))

        reserva.nombre = nombre
        reserva.email = email
        reserva.telefono = telefono
        reserva.idea = idea
        reserva.fecha = fecha
        reserva.hora = hora
        db.session.commit()
        flash("Reserva actualizada correctamente. ✏️", "success")
        return redirect(url_for("panel.admin"))

    return render_template("editar.html", reserva=reserva)


@panel_bp.route("/subir_flash", methods=["POST"])
@admin_requerido
def subir_flash():
    titulo = (request.form.get("titulo") or "").strip()
    archivo = request.files.get("imagen")

    if archivo and archivo.filename and titulo:
        try:
            url_imagen = subir_imagen_flash(archivo)
            db.session.add(Flash(titulo=titulo, imagen=url_imagen))
            db.session.commit()
            flash("¡Flash subido con éxito! 🎨", "success")
        except Exception as exc:
            flash(f"❌ Error al subir la imagen: {exc}", "error")
    else:
        flash("❌ Debes incluir un título y una imagen válida.", "error")
    return redirect(url_for("panel.admin"))


@panel_bp.route("/borrar_flash/<int:id>", methods=["POST"])
@admin_requerido
def borrar_flash(id):
    flash_item = db.session.get(Flash, id)
    if flash_item:
        db.session.delete(flash_item)
        db.session.commit()
        flash("Flash eliminado. 🗑️", "success")
    else:
        flash("❌ El flash no existe.", "error")
    return redirect(url_for("panel.admin"))


@panel_bp.route("/exportar")
@admin_requerido
def exportar():
    reservas = Reserva.query.order_by(Reserva.fecha.desc()).all()
    output = io.StringIO()
    output.write("=== REPORTE FINANCIERO INKFLOW ===\n\n")
    for r in reservas:
        estado_pago = "Pagado" if r.pagado else "Pendiente"
        estado_saldo = "Pagado" if r.saldo_pagado else "Pendiente"
        tel = r.telefono or "N/A"
        output.write(f"Cliente: {r.nombre} | Email: {r.email} | Tel: {tel} | Idea: {r.idea}\n")
        output.write(
            f"Fecha: {r.fecha} {r.hora} | Total: ${r.precio:,.0f} | "
            f"Depósito: ${r.deposito:,.0f} ({estado_pago}) | Saldo: {estado_saldo} | Cita: {r.estado}\n"
        )
        output.write("-" * 50 + "\n")

    return Response(
        output.getvalue(),
        mimetype="text/plain",
        headers={"Content-Disposition": "attachment;filename=reporte_inkflow.txt"},
    )


@panel_bp.route("/exportar-csv")
@admin_requerido
def exportar_csv():
    reservas = Reserva.query.order_by(Reserva.fecha.desc()).all()
    output = io.StringIO()
    output.write("\ufeff")
    writer = csv.writer(output)
    writer.writerow(
        [
            "ID", "Cliente", "Email", "WhatsApp", "Idea", "Fecha", "Hora",
            "Total (COP)", "Depósito (COP)", "Abono", "Saldo Pagado", "Estado",
        ]
    )
    for r in reservas:
        writer.writerow(
            [
                r.id,
                r.nombre,
                r.email,
                r.telefono or "",
                r.idea,
                r.fecha,
                r.hora,
                r.precio or 0,
                r.deposito or 0,
                "Pagado" if r.pagado else "Pendiente",
                "Pagado" if r.saldo_pagado else "Pendiente",
                r.estado,
            ]
        )

    return Response(
        output.getvalue(),
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment;filename=reporte_inkflow.csv"},
    )


@panel_bp.route("/configuracion", methods=["GET", "POST"])
@admin_requerido
def configuracion():
    config = Configuracion.obtener_o_crear()

    if request.method == "POST":
        nombre_artista = (request.form.get("nombre_artista") or "").strip()
        titulo_principal = (request.form.get("titulo_principal") or "").strip()
        if not nombre_artista or not titulo_principal:
            flash("❌ El nombre artístico y el título principal son obligatorios.", "error")
            return redirect(url_for("panel.configuracion"))

        link_pago = _normalizar_url_pago(request.form.get("link_pago") or "")
        if link_pago is None:
            flash("❌ El link de pago debe ser una URL válida (http:// o https://).", "error")
            return redirect(url_for("panel.configuracion"))

        config.nombre_artista = nombre_artista
        config.biografia = (request.form.get("biografia") or "").strip()
        config.instagram = (request.form.get("instagram") or "").strip().lstrip("@")
        config.whatsapp = (request.form.get("whatsapp") or "").strip()
        config.titulo_principal = titulo_principal
        config.link_pago = link_pago
        config.nequi = (request.form.get("nequi") or "").strip()
        config.daviplata = (request.form.get("daviplata") or "").strip()
        config.titular_pago = (request.form.get("titular_pago") or "").strip()
        db.session.commit()
        flash("¡Configuración guardada! Tus métodos de pago y página están actualizados. ✨", "success")
        return redirect(url_for("panel.configuracion"))

    return render_template("configuracion.html", config=config)


@panel_bp.route("/guardar-link-pago", methods=["POST"])
@admin_requerido
def guardar_link_pago():
    nequi = (request.form.get("nequi") or "").strip()
    titular_pago = (request.form.get("titular_pago") or "").strip()
    link_pago = _normalizar_url_pago(request.form.get("link_pago") or "")
    if link_pago is None:
        flash("❌ El link de pago debe ser una URL válida (http:// o https://).", "error")
        return redirect(url_for("panel.admin"))
    if not nequi and not link_pago:
        flash("⚠️ Ingresa al menos tu número de Nequi o un Link de Pago.", "error")
        return redirect(url_for("panel.admin"))

    config = Configuracion.obtener_o_crear()
    if nequi:
        config.nequi = nequi
    if titular_pago:
        config.titular_pago = titular_pago
    if link_pago:
        config.link_pago = link_pago
    db.session.commit()
    flash("¡Método de pago guardado! Ya puedes cobrar tus citas. 💳", "success")
    return redirect(url_for("panel.admin"))