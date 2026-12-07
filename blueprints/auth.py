"""Blueprint de autenticación del panel."""
import os
import secrets
from flask import Blueprint, flash, redirect, render_template, request, session, url_for

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if session.get("logged_in"):
        return redirect(url_for("panel.admin"))

    if request.method == "POST":
        usuario = request.form.get("usuario") or ""
        contrasena = request.form.get("contrasena") or ""
        usuario_correcto = os.environ.get("ADMIN_USER")
        contrasena_correcta = os.environ.get("ADMIN_PASS")

        if not usuario_correcto or not contrasena_correcta:
            flash("⚠️ Acceso deshabilitado: faltan credenciales de administrador en el servidor.", "error")
            return redirect(url_for("auth.login"))

        if secrets.compare_digest(usuario, usuario_correcto) and secrets.compare_digest(
            contrasena, contrasena_correcta
        ):
            session.permanent = True
            session["logged_in"] = True
            flash("¡Bienvenido al panel de administración! 👋", "success")
            return redirect(url_for("panel.admin"))

        flash("Usuario o contraseña incorrectos. 🚫", "error")
        return redirect(url_for("auth.login"))

    return render_template("login.html")


@auth_bp.route("/logout")
def logout():
    session.pop("logged_in", None)
    flash("Has cerrado sesión correctamente. 🔒", "success")
    return redirect(url_for("auth.login"))
