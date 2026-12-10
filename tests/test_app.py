import os
import shutil
import sqlite3
import sys
from unittest.mock import patch
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app_factory import create_app
from config import normalizar_database_url
from extensions import db
from models import Configuracion, Reserva
from scripts.backup_db import crear_backup_json
from scripts.migrar_sqlite_a_db import migrar_desde_sqlite
from scripts.restore_db import restaurar_backup_json


@pytest.fixture
def client(tmp_path, monkeypatch):
    db_file = tmp_path / "test_inkflow.db"
    monkeypatch.setenv("TEST_DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("ADMIN_USER", "admin_test")
    monkeypatch.setenv("ADMIN_PASS", "clave_segura_test")
    monkeypatch.setenv("SECRET_KEY", "test-secret-key")
    monkeypatch.delenv("TELEGRAM_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)

    app = create_app("testing")
    with app.app_context():
        db.create_all()
        Configuracion.obtener_o_crear()

    with app.test_client() as test_client:
        yield test_client

    with app.app_context():
        db.session.remove()
        db.engine.dispose()


def test_public_pages_health_and_errors(client):
    assert client.get("/").status_code == 200
    assert client.get("/login").status_code == 200
    assert client.get("/mi-perfil").status_code == 200
    assert client.get("/dejar-resena").status_code == 200
    assert client.get("/billing/estado").status_code == 200

    health = client.get("/health")
    assert health.status_code == 200
    assert health.get_json()["database"] == "ok"
    assert health.get_json()["timezone"] == "America/Bogota"

    assert client.get("/ruta-inexistente-404").status_code == 404
    assert client.get("/superadmin/").status_code == 403


def test_config_normalization_and_production_guards(monkeypatch):
    assert normalizar_database_url("postgres://u:p@h:5432/db") == "postgresql://u:p@h:5432/db"
    assert normalizar_database_url("postgresql://u:p@h/db") == "postgresql://u:p@h/db"

    monkeypatch.delenv("SECRET_KEY", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app("production")


def test_admin_requires_login_and_login_flow(client):
    res = client.get("/admin", follow_redirects=False)
    assert res.status_code == 302
    assert "/login" in res.headers["Location"]

    bad = client.post("/login", data={"usuario": "admin_test", "contrasena": "wrong"}, follow_redirects=True)
    assert "incorrectos" in bad.get_data(as_text=True)

    ok = client.post("/login", data={"usuario": "admin_test", "contrasena": "clave_segura_test"}, follow_redirects=True)
    assert ok.status_code == 200
    assert "Panel de Administrador" in ok.get_data(as_text=True)

    already = client.get("/login", follow_redirects=False)
    assert already.status_code == 302
    assert "/admin" in already.headers["Location"]


def test_reservar_validations_and_telegram(client):
    past = client.post("/reservar", data={
        "nombre": "Ana", "email": "ana@test.com", "telefono": "3001112233",
        "idea": "Rosa", "precio": "100000", "deposito": "30000",
        "fecha": "2020-01-01", "hora": "10:00",
    }, follow_redirects=True)
    assert "pasado" in past.get_data(as_text=True)

    over = client.post("/reservar", data={
        "nombre": "Ana", "email": "ana@test.com", "telefono": "3001112233",
        "idea": "Rosa", "precio": "100000", "deposito": "150000",
        "fecha": "2099-11-20", "hora": "10:00",
    }, follow_redirects=True)
    assert "no puede ser mayor" in over.get_data(as_text=True)

    ok = client.post("/reservar", data={
        "nombre": "Carlos", "email": "carlos@test.com", "telefono": "3001234567",
        "idea": "Lobo", "precio": "300000", "deposito": "90000",
        "fecha": "2099-12-10", "hora": "15:00",
    }, follow_redirects=True)
    assert "Cita Pre-Agendada" in ok.get_data(as_text=True)

    dup = client.post("/reservar", data={
        "nombre": "Luis", "email": "luis@test.com", "telefono": "3009998877",
        "idea": "Aguila", "precio": "250000", "deposito": "70000",
        "fecha": "2099-12-10", "hora": "15:00",
    }, follow_redirects=True)
    assert "ya está reservado" in dup.get_data(as_text=True)


def test_telegram_called_when_configured(client, monkeypatch):
    monkeypatch.setenv("TELEGRAM_TOKEN", "fake-token")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "99999")
    with patch("services.notificaciones.requests.post") as mock_post:
        res = client.post("/reservar", data={
            "nombre": "Sofia", "email": "sofia@test.com", "telefono": "3102223344",
            "idea": "Mariposa", "precio": "200000", "deposito": "60000",
            "fecha": "2099-12-11", "hora": "11:00",
        }, follow_redirects=True)
        assert res.status_code == 200
        assert mock_post.called


def test_post_only_routes_block_get_and_work_with_post(client):
    client.post("/login", data={"usuario": "admin_test", "contrasena": "clave_segura_test"})
    client.post("/reservar", data={
        "nombre": "Marta", "email": "marta@test.com", "telefono": "3204445566",
        "idea": "Sol", "precio": "180000", "deposito": "50000",
        "fecha": "2099-12-15", "hora": "16:00",
    })

    get_del = client.get("/borrar/1", follow_redirects=True)
    assert "no permitida" in get_del.get_data(as_text=True)

    pay = client.post("/pagar_deposito/1", follow_redirects=True)
    assert "confirmado" in pay.get_data(as_text=True)

    done = client.post("/completar/1", follow_redirects=True)
    assert "completado" in done.get_data(as_text=True)
    assert "Chart" in done.get_data(as_text=True)

    assert client.get("/exportar").status_code == 200
    csv_res = client.get("/exportar-csv")
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.content_type

    post_del = client.post("/borrar/1", follow_redirects=True)
    assert "eliminada" in post_del.get_data(as_text=True)


def test_mi_perfil_double_verification_and_rate_limit(client):
    client.post("/reservar", data={
        "nombre": "Andres", "email": "andres@test.com", "telefono": "3157778899",
        "idea": "Fenix", "precio": "400000", "deposito": "120000",
        "fecha": "2099-12-22", "hora": "13:00",
    })

    wrong = client.post("/mi-perfil", data={"email": "andres@test.com", "telefono": "3000000000"})
    assert "No encontramos reservas con esos datos" in wrong.get_data(as_text=True)
    assert "Fenix" not in wrong.get_data(as_text=True)

    ok = client.post("/mi-perfil", data={"email": "andres@test.com", "telefono": "3157778899"})
    html_ok = ok.get_data(as_text=True)
    assert "Fenix" in html_ok
    assert "8899" in html_ok
    assert "3157778899" not in html_ok

    for _ in range(5):
        blocked = client.post("/mi-perfil", data={"email": "andres@test.com", "telefono": "3000000001"})
    assert "Superaste el límite de intentos" in blocked.get_data(as_text=True)


def test_persistence_across_app_restarts(tmp_path, monkeypatch):
    db_file = tmp_path / "persist.db"
    monkeypatch.setenv("TEST_DATABASE_URL", f"sqlite:///{db_file.as_posix()}")

    # Arranque 1: guardar una reserva
    app1 = create_app("testing")
    with app1.app_context():
        db.create_all()
        db.session.add(
            Reserva(
                nombre="Persistente",
                email="persist@test.com",
                idea="Dragón",
                fecha="2099-12-30",
                hora="10:00",
                precio=500000,
                deposito=150000,
                telefono="3001112233",
            )
        )
        db.session.commit()
        db.session.remove()
        db.engine.dispose()

    # Arranque 2 (simula reinicio de servidor): el dato sigue ahí
    app2 = create_app("testing")
    with app2.app_context():
        encontrada = Reserva.query.filter_by(email="persist@test.com").first()
        assert encontrada is not None
        assert encontrada.nombre == "Persistente"
        db.session.remove()
        db.engine.dispose()


def test_sqlite_copy_migration_and_backup_restore(tmp_path, monkeypatch):
    # 1. Crear copia SQLite origen (o copiar inkflow.db real sin modificar el original)
    origen_real = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "inkflow.db")
    copia_sqlite = tmp_path / "copia_inkflow.db"
    if os.path.exists(origen_real):
        shutil.copy2(origen_real, copia_sqlite)
    else:
        conn = sqlite3.connect(copia_sqlite)
        conn.execute(
            "CREATE TABLE reservas (id INTEGER PRIMARY KEY, nombre TEXT, email TEXT, idea TEXT, "
            "fecha TEXT, hora TEXT, precio REAL, deposito REAL, pagado BOOLEAN, estado TEXT, telefono TEXT)"
        )
        conn.execute(
            "INSERT INTO reservas VALUES (1, 'Demo', 'demo@inkflow.co', 'Rosa', '2099-12-01', '14:00', 100000, 30000, 0, 'pendiente', '3001234567')"
        )
        conn.commit()
        conn.close()

    destino_db = tmp_path / "destino_orm.db"
    monkeypatch.setenv("TEST_DATABASE_URL", f"sqlite:///{destino_db.as_posix()}")

    conteos = migrar_desde_sqlite(str(copia_sqlite), env_name="testing")
    for tabla, (origen, destino) in conteos.items():
        assert destino == origen, f"Discrepancia en {tabla}: {origen} != {destino}"

    # 2. Backup JSON -> borrar reservas -> restaurar y verificar
    backup_file = tmp_path / "backup_test.json"
    conteo_backup = crear_backup_json(str(backup_file), env_name="testing")
    assert conteo_backup["reservas"] == conteos["reservas"][1]

    app_tmp = create_app("testing")
    with app_tmp.app_context():
        Reserva.query.delete()
        db.session.commit()
        assert Reserva.query.count() == 0
        db.session.remove()
        db.engine.dispose()

    restaurado = restaurar_backup_json(str(backup_file), env_name="testing")
    assert restaurado["reservas"][0] == restaurado["reservas"][1]
    assert restaurado["reservas"][1] == conteos["reservas"][1]
