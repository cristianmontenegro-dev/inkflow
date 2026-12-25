"""Punto de entrada WSGI para Gunicorn (Procfile: web: gunicorn App:app) y ejecución local."""
import os

from sqlalchemy import inspect

from app_factory import create_app
from extensions import db

app = create_app()

if __name__ == "__main__":
    with app.app_context():
        if not inspect(db.engine).has_table("reservas"):
            db.create_all()
    port = int(os.environ.get("PORT", "5000"))
    debug_mode = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
    app.run(host="0.0.0.0", port=port, debug=debug_mode)
