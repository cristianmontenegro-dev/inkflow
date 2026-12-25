"""Blueprint de autenticación del panel."""
import os
import secrets
import time

from flask import Blueprint, flash, redirect, render_template, request, session, url_for

auth_bp = Blueprint("auth", __name__)

MAX_LOGIN_INTENTOS = 5
BLOQUEO_LOGIN_SEGUNDOS = 300


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if session.get("logged_in"):
        return redirect(url_for("panel.admin"))

    if request.method == "POST":
        ahora = time.time()
        bloqueado_hasta = session.get("login_bloqueado_hasta", 0)
        if bloqueado_hasta > ahora:
            minutos = max(1, int((bloqueado_hasta - ahora + 59) // 60))
            flash(
                f"🚫 Demasiados intentos fallidos. Espera {minutos} minuto(s) antes de reintentar.",
                "error",
            )
            return redirect(url_for("auth.login"))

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
            session.clear()
            session.permanent = True
            session["logged_in"] = True
            flash("¡Bienvenido al panel de administración! 👋", "success")
            return redirect(url_for("panel.admin"))

        intentos = session.get("login_intentos", 0) + 1
        if intentos >= MAX_LOGIN_INTENTOS:
            session["login_bloqueado_hasta"] = ahora + BLOQUEO_LOGIN_SEGUNDOS
            session["login_intentos"] = 0
            flash("🚫 Demasiados intentos fallidos. Acceso bloqueado temporalmente por 5 minutos.", "error")
        else:
            session["login_intentos"] = intentos
            flash("Usuario o contraseña incorrectos. 🚫", "error")
        return redirect(url_for("auth.login"))

    return render_template("login.html")


@auth_bp.route("/logout")
def logout():
    session.pop("logged_in", None)
    flash("Has cerrado sesión correctamente. 🔒", "success")
    return redirect(url_for("auth.login"))
