"""Configuración por entorno para InkFlow."""
from datetime import timedelta
import os
import secrets


def normalizar_database_url(url: str | None) -> str | None:
    """Convierte postgres:// (formato antiguo Render/Heroku) a postgresql:// para SQLAlchemy 2.x."""
    if not url:
        return None
    url = url.strip()
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql://", 1)
    return url


def _sqlite_uri_desde_ruta(ruta: str) -> str:
    ruta_abs = os.path.abspath(ruta).replace("\\", "/")
    return f"sqlite:///{ruta_abs}"


class BaseConfig:
    TIMEZONE = "America/Bogota"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
    }
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = False
    PERMANENT_SESSION_LIFETIME = timedelta(hours=12)
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5 MB máx por imagen

    CLOUDINARY_CLOUD_NAME = os.environ.get("CLOUDINARY_CLOUD_NAME")
    CLOUDINARY_API_KEY = os.environ.get("CLOUDINARY_API_KEY")
    CLOUDINARY_API_SECRET = os.environ.get("CLOUDINARY_API_SECRET")


class DevelopmentConfig(BaseConfig):
    DEBUG = False
    SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
    SQLALCHEMY_DATABASE_URI = (
        normalizar_database_url(os.environ.get("DATABASE_URL"))
        or _sqlite_uri_desde_ruta(
            os.environ.get(
                "DATABASE_PATH",
                os.path.join(os.path.dirname(os.path.abspath(__file__)), "inkflow.db"),
            )
        )
    )
class TestingConfig(BaseConfig):
    TESTING = True
    DEBUG = False
    SECRET_KEY = os.environ.get("SECRET_KEY") or "inkflow-testing-secret-key"
    WTF_CSRF_ENABLED = False  
    SQLALCHEMY_DATABASE_URI = (
        normalizar_database_url(os.environ.get("TEST_DATABASE_URL"))
        or "sqlite:///:memory:"
    )

class ProductionConfig(BaseConfig):
    DEBUG = False
    SESSION_COOKIE_SECURE = True
    SECRET_KEY = os.environ.get("SECRET_KEY")
    SQLALCHEMY_DATABASE_URI = normalizar_database_url(os.environ.get("DATABASE_URL"))


CONFIG_BY_ENV = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
