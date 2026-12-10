"""Registro centralizado de Blueprints."""
from blueprints.auth import auth_bp
from blueprints.billing import billing_bp
from blueprints.panel import panel_bp
from blueprints.publico import publico_bp
from blueprints.superadmin import superadmin_bp
from blueprints.webhooks import webhooks_bp


def registrar_blueprints(app) -> None:
    app.register_blueprint(publico_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(webhooks_bp)
    app.register_blueprint(panel_bp)
    app.register_blueprint(billing_bp)
    app.register_blueprint(superadmin_bp)
