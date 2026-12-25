"""Restaura un respaldo JSON de InkFlow de forma transaccional y verifica conteos.

Uso:
    python scripts/restore_db.py --input ./backups/inkflow_20261207.json --confirm
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import text

from app_factory import create_app
from extensions import db
from models import Configuracion, Flash, Resena, Reserva, Suscriptor


def restaurar_backup_json(ruta_entrada: str, env_name: str | None = None) -> dict[str, tuple[int, int]]:
    with open(ruta_entrada, "r", encoding="utf-8") as fh:
        payload = json.load(fh)

    data = payload["data"]
    app = create_app(env_name)

    with app.app_context():
        db.create_all()
        try:
            # Limpiar en orden seguro antes de restaurar
            Reserva.query.delete()
            Flash.query.delete()
            Resena.query.delete()
            Suscriptor.query.delete()
            Configuracion.query.delete()

            for item in data.get("configuracion", []):
                db.session.add(Configuracion(**item))
            for item in data.get("reservas", []):
                db.session.add(Reserva(**item))
            for item in data.get("flashes", []):
                db.session.add(Flash(**item))
            for item in data.get("resenas", []):
                db.session.add(Resena(**item))
            for item in data.get("suscriptores", []):
                db.session.add(Suscriptor(**item))

            db.session.commit()
        except Exception:
            db.session.rollback()
            raise

        if db.engine.dialect.name == "postgresql":
            for tabla in ("configuracion", "reservas", "flashes", "resenas", "suscriptores"):
                db.session.execute(
                    text(
                        f"SELECT setval(pg_get_serial_sequence('{tabla}', 'id'), "
                        f"COALESCE((SELECT MAX(id) FROM {tabla}), 1), true)"
                    )
                )
            db.session.commit()

        return {
            "configuracion": (len(data.get("configuracion", [])), Configuracion.query.count()),
            "reservas": (len(data.get("reservas", [])), Reserva.query.count()),
            "flashes": (len(data.get("flashes", [])), Flash.query.count()),
            "resenas": (len(data.get("resenas", [])), Resena.query.count()),
            "suscriptores": (len(data.get("suscriptores", [])), Suscriptor.query.count()),
        }


def main():
    parser = argparse.ArgumentParser(description="Restauración transaccional desde JSON.")
    parser.add_argument("--input", required=True, help="Archivo JSON generado por backup_db.py.")
    parser.add_argument("--confirm", action="store_true", help="Confirma sobrescribir la BD destino.")
    parser.add_argument("--env", default=None, help="Entorno Flask.")
    args = parser.parse_args()

    if not args.confirm:
        print("Error: pasa --confirm para confirmar la restauración (sobrescribirá las tablas destino).")
        sys.exit(1)

    res = restaurar_backup_json(args.input, args.env)
    for tabla, (esperado, actual) in res.items():
        print(f" - {tabla}: esperado={esperado}, restaurado={actual}")
        if esperado != actual:
            sys.exit(1)
    print("Restauración verificada con éxito.")


if __name__ == "__main__":
    main()
