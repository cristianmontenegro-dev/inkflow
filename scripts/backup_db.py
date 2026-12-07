"""Genera un respaldo portátil en JSON (o pg_dump) de la base de datos de InkFlow.

Uso:
    python scripts/backup_db.py
    python scripts/backup_db.py --output ./backups/respaldo.json
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app_factory import create_app
from models import Configuracion, Flash, Resena, Reserva, Suscriptor
from services import ahora_bogota


def crear_backup_json(ruta_salida: str, env_name: str | None = None) -> dict:
    app = create_app(env_name)
    os.makedirs(os.path.dirname(os.path.abspath(ruta_salida)), exist_ok=True)

    with app.app_context():
        payload = {
            "meta": {
                "app": "InkFlow",
                "timezone": "America/Bogota",
                "created_at": ahora_bogota().isoformat(),
                "engine": app.config["SQLALCHEMY_DATABASE_URI"].split("://")[0],
            },
            "data": {
                "configuracion": [c.to_dict() for c in Configuracion.query.order_by(Configuracion.id).all()],
                "reservas": [r.to_dict() for r in Reserva.query.order_by(Reserva.id).all()],
                "flashes": [f.to_dict() for f in Flash.query.order_by(Flash.id).all()],
                "resenas": [r.to_dict() for r in Resena.query.order_by(Resena.id).all()],
                "suscriptores": [s.to_dict() for s in Suscriptor.query.order_by(Suscriptor.id).all()],
            },
        }

    with open(ruta_salida, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)

    return {tabla: len(filas) for tabla, filas in payload["data"].items()}


def crear_pg_dump(ruta_salida: str) -> None:
    db_url = os.environ.get("DATABASE_URL", "")
    if not db_url.startswith(("postgres://", "postgresql://")):
        raise RuntimeError("DATABASE_URL no apunta a PostgreSQL.")
    if not shutil.which("pg_dump"):
        raise RuntimeError("pg_dump no está instalado en este sistema.")
    db_url_norm = db_url.replace("postgres://", "postgresql://", 1)
    os.makedirs(os.path.dirname(os.path.abspath(ruta_salida)), exist_ok=True)
    subprocess.run(["pg_dump", db_url_norm, "-f", ruta_salida], check=True)


def main():
    parser = argparse.ArgumentParser(description="Respaldo de base de datos InkFlow.")
    parser.add_argument("--output", default=None, help="Ruta de salida del backup.")
    parser.add_argument("--pg-dump", action="store_true", help="Usar pg_dump nativo (requiere PostgreSQL client).")
    parser.add_argument("--env", default=None, help="Entorno Flask.")
    args = parser.parse_args()

    sello = ahora_bogota().strftime("%Y%m%d_%H%M%S")
    if args.pg_dump:
        salida = args.output or os.path.join("backups", f"inkflow_{sello}.sql")
        crear_pg_dump(salida)
        print(f"Respaldo SQL generado en: {salida}")
    else:
        salida = args.output or os.path.join("backups", f"inkflow_{sello}.json")
        conteos = crear_backup_json(salida, args.env)
        print(f"Respaldo JSON generado en: {salida} -> {conteos}")


if __name__ == "__main__":
    main()
