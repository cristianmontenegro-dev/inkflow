"""Migra datos desde una COPIA de SQLite (inkflow.db) hacia la BD destino (PostgreSQL/SQLAlchemy).

Uso:
    python scripts/migrar_sqlite_a_db.py --sqlite ./copia_inkflow.db
"""
import argparse
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import text

from app_factory import create_app
from extensions import db
from models import Configuracion, Flash, Resena, Reserva, Suscriptor


def migrar_desde_sqlite(ruta_sqlite: str, env_name: str | None = None) -> dict[str, tuple[int, int]]:
    if not os.path.exists(ruta_sqlite):
        raise FileNotFoundError(f"No existe la copia SQLite en: {ruta_sqlite}")

    # Lectura de solo lectura sobre la copia SQLite
    uri_ro = f"file:{os.path.abspath(ruta_sqlite)}?mode=ro"
    src_conn = sqlite3.connect(uri_ro, uri=True)
    src_conn.row_factory = sqlite3.Row
    src_cur = src_conn.cursor()

    def leer_tabla(nombre: str) -> list[sqlite3.Row]:
        existe = src_cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name=?", (nombre,)
        ).fetchone()
        if not existe:
            return []
        return src_cur.execute(f"SELECT * FROM {nombre}").fetchall()

    filas_config = leer_tabla("configuracion")
    filas_reservas = leer_tabla("reservas")
    filas_flashes = leer_tabla("flashes")
    filas_resenas = leer_tabla("resenas")
    filas_suscriptores = leer_tabla("suscriptores")
    src_conn.close()

    app = create_app(env_name)
    resultados: dict[str, tuple[int, int]] = {}

    with app.app_context():
        db.create_all()

        # Configuracion
        for row in filas_config:
            keys = row.keys()
            existente = db.session.get(Configuracion, row["id"])
            if not existente:
                db.session.add(
                    Configuracion(
                        id=row["id"],
                        nombre_artista=row["nombre_artista"] or "Cristian Rojas",
                        biografia=row["biografia"] or "",
                        instagram=row["instagram"] or "",
                        whatsapp=row["whatsapp"] or "",
                        titulo_principal=row["titulo_principal"] or "",
                        link_pago=(row["link_pago"] if "link_pago" in keys else "") or "",
                        nequi=(row["nequi"] if "nequi" in keys else "") or "",
                        daviplata=(row["daviplata"] if "daviplata" in keys else "") or "",
                        titular_pago=(row["titular_pago"] if "titular_pago" in keys else "") or "",
                    )
                )

        # Reservas
        for row in filas_reservas:
            keys = row.keys()
            if not db.session.get(Reserva, row["id"]):
                db.session.add(
                    Reserva(
                        id=row["id"],
                        nombre=row["nombre"],
                        email=row["email"],
                        idea=row["idea"],
                        fecha=row["fecha"],
                        hora=row["hora"],
                        precio=float(row["precio"] or 0),
                        deposito=float(row["deposito"] or 0),
                        pagado=bool(row["pagado"]),
                        saldo_pagado=(bool(row["saldo_pagado"]) if "saldo_pagado" in keys else False),
                        estado=row["estado"] or "pendiente",
                        telefono=(row["telefono"] if "telefono" in keys else "") or "",
                    )
                )

        # Flashes
        for row in filas_flashes:
            if not db.session.get(Flash, row["id"]):
                db.session.add(Flash(id=row["id"], titulo=row["titulo"], imagen=row["imagen"]))

        # Resenas
        for row in filas_resenas:
            if not db.session.get(Resena, row["id"]):
                db.session.add(
                    Resena(
                        id=row["id"],
                        email=row["email"],
                        comentario=row["comentario"],
                        estrellas=int(row["estrellas"]),
                    )
                )

        # Suscriptores
        for row in filas_suscriptores:
            if not db.session.get(Suscriptor, row["id"]) and not Suscriptor.query.filter_by(email=row["email"]).first():
                db.session.add(Suscriptor(id=row["id"], email=row["email"]))

        db.session.commit()

        # Sincronizar secuencias autoincrementales en PostgreSQL
        if db.engine.dialect.name == "postgresql":
            for tabla in ("configuracion", "reservas", "flashes", "resenas", "suscriptores"):
                db.session.execute(
                    text(
                        f"SELECT setval(pg_get_serial_sequence('{tabla}', 'id'), "
                        f"COALESCE((SELECT MAX(id) FROM {tabla}), 1), true)"
                    )
                )
            db.session.commit()

        resultados = {
            "configuracion": (len(filas_config), Configuracion.query.count()),
            "reservas": (len(filas_reservas), Reserva.query.count()),
            "flashes": (len(filas_flashes), Flash.query.count()),
            "resenas": (len(filas_resenas), Resena.query.count()),
            "suscriptores": (len(filas_suscriptores), Suscriptor.query.count()),
        }

    return resultados


def main():
    parser = argparse.ArgumentParser(description="Migra datos desde una copia de SQLite a la BD actual.")
    parser.add_argument("--sqlite", required=True, help="Ruta a la COPIA de inkflow.db (nunca el original).")
    parser.add_argument("--env", default=None, help="Entorno Flask (development/production/testing).")
    args = parser.parse_args()

    res = migrar_desde_sqlite(args.sqlite, args.env)
    print("=== VERIFICACIÓN DE MIGRACIÓN (origen -> destino) ===")
    todo_ok = True
    for tabla, (origen, destino) in res.items():
        estado = "OK" if destino >= origen else "ERROR"
        if estado != "OK":
            todo_ok = False
        print(f" - {tabla}: {origen} -> {destino} [{estado}]")
    if not todo_ok:
        sys.exit(1)
    print("Migración completada y verificada sin pérdida de filas.")


if __name__ == "__main__":
    main()
