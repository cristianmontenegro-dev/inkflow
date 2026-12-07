"""Application Factory de InkFlow."""
import logging
import os
from dotenv import load_dotenv
from flask import Flask, flash, redirect, render_template, session, url_for
from sqlalchemy import inspect

from blueprints import registrar_blueprints
from config import CONFIG_BY_ENV
from extensions import db, migrate
import models  # noqa: F401 - asegura registro de modelos para Flask-Migrate
from services import (
    configurar_cloudinary,
    limpiar_telefono_wa,
    link_whatsapp_pago,
    mensaje_cobro_wa,
    tiene_metodo_pago,
)

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("inkflow")


def create_app(config_name: str | None = None) -> Flask:
    env = (config_name or os.environ.get("FLASK_ENV") or "development").strip().lower()
    config_class = CONFIG_BY_ENV.get(env, CONFIG_BY_ENV["development"])

    app = Flask(__name__)
    app.config.from_object(config_class)

    if env == "production":
        if not app.config.get("SECRET_KEY"):
            raise RuntimeError("Falta SECRET_KEY en variables de entorno para producción.")
        if not app.config.get("SQLALCHEMY_DATABASE_URI"):
            raise RuntimeError("Falta DATABASE_URL en variables de entorno para producción.")

    db.init_app(app)
    migrate.init_app(app, db)
    configurar_cloudinary(app)
    registrar_blueprints(app)

    @app.after_request
    def agregar_headers_seguridad(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    @app.context_processor
    def utility_processor():
        return dict(
            tiene_metodo_pago=tiene_metodo_pago,
            mensaje_cobro_wa=mensaje_cobro_wa,
            link_whatsapp_pago=link_whatsapp_pago,
            limpiar_telefono_wa=limpiar_telefono_wa,
        )

    @app.errorhandler(403)
    def acceso_prohibido(error):
        return render_template("403.html"), 403

    @app.errorhandler(404)
    def pagina_no_encontrada(error):
        return render_template("404.html"), 404

    @app.errorhandler(405)
    def metodo_no_permitido(error):
        flash("⚠️ Acción no permitida por enlace directo.", "error")
        if session.get("logged_in"):
            return redirect(url_for("panel.admin"))
        return redirect(url_for("publico.inicio"))

    @app.errorhandler(500)
    def error_interno(error):
        logger.exception("Error interno 500: %s", error)
        db.session.rollback()
        return render_template("500.html"), 500

    with app.app_context():
        if not app.config.get("TESTING"):
            inspector = inspect(db.engine)
            if not inspector.has_table("reservas") and app.config["SQLALCHEMY_DATABASE_URI"].startswith("sqlite:///"):
                db.create_all()

    return app
