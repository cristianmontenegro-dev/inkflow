import hashlib
import json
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
from services.pagos import (
    generar_firma_integridad,
    generar_url_wompi,
    generar_url_wompi_saldo,
    generar_url_wompi_total,
    link_whatsapp_pago,
)
from blueprints.webhooks import _calcular_checksum_wompi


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


def test_wompi_signature_url_billing_and_whatsapp(client, monkeypatch):
    monkeypatch.setenv("WOMPI_PUBLIC_KEY", "pub_test_12345")
    monkeypatch.setenv("WOMPI_INTEGRITY_SECRET", "test_integrity_secret")

    client.post("/reservar", data={
        "nombre": "Valeria", "email": "valeria@test.com", "telefono": "573001234567",
        "idea": "Loto", "precio": "200000", "deposito": "60000",
        "fecha": "2099-12-25", "hora": "10:00",
    })

    with client.application.app_context():
        reserva = Reserva.query.filter_by(email="valeria@test.com").first()
        reserva_id = reserva.id
        config = Configuracion.obtener_o_crear()
        esperado = hashlib.sha256(f"reserva_{reserva_id}6000000COPtest_integrity_secret".encode("utf-8")).hexdigest()
        assert generar_firma_integridad(f"reserva_{reserva_id}", 6000000, "COP") == esperado

        url_wompi = generar_url_wompi(reserva)
        assert "public-key=pub_test_12345" in url_wompi
        assert f"reference=reserva_{reserva_id}" in url_wompi
        assert "amount-in-cents=6000000" in url_wompi
        assert f"signature:integrity={esperado}" in url_wompi

        wa = link_whatsapp_pago(reserva, config)
        assert "phone=573001234567" in wa
        assert "5757" not in wa
        assert "signature%3Aintegrity" in wa

    billing_res = client.get(f"/billing/pagar/{reserva_id}", follow_redirects=False)
    assert billing_res.status_code == 302
    assert url_wompi == billing_res.headers["Location"]


def test_wompi_webhook_approved_and_signature_validation(client, monkeypatch):
    client.post("/reservar", data={
        "nombre": "Mateo", "email": "mateo@test.com", "telefono": "3105556677",
        "idea": "Serpiente", "precio": "300000", "deposito": "90000",
        "fecha": "2099-12-26", "hora": "14:00",
    })
    with client.application.app_context():
        reserva_id = Reserva.query.filter_by(email="mateo@test.com").first().id

    payload_dict = {
        "event": "transaction.updated",
        "data": {"transaction": {"status": "APPROVED", "reference": f"reserva_{reserva_id}"}},
        "timestamp": 1700000000,
    }
    raw_body = json.dumps(payload_dict)

    # 1. Con secreto configurado, firma inválida -> 401
    monkeypatch.setenv("WOMPI_EVENT_SECRET", "evt_secret_prod")
    bad = client.post(
        "/webhook/wompi",
        data=raw_body,
        content_type="application/json",
        headers={"X-Event-Checksum": "firma_falsa", "X-Event-Timestamp": "1700000000"},
    )
    assert bad.status_code == 401

    # 2. Firma válida -> 200 y reserva.pagado == True
    firma_ok = hashlib.sha256(f"1700000000{raw_body}evt_secret_prod".encode("utf-8")).hexdigest()
    ok = client.post(
        "/webhook/wompi",
        data=raw_body,
        content_type="application/json",
        headers={"X-Event-Checksum": firma_ok, "X-Event-Timestamp": "1700000000"},
    )
    assert ok.status_code == 200
    with client.application.app_context():
        assert db.session.get(Reserva, reserva_id).pagado is True


def test_csrf_enforced_when_enabled_and_webhook_exempt(tmp_path, monkeypatch):
    db_file = tmp_path / "csrf_test.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    monkeypatch.setenv("SECRET_KEY", "csrf-test-secret")
    monkeypatch.setenv("ADMIN_USER", "admin_test")
    monkeypatch.setenv("ADMIN_PASS", "clave_segura_test")
    monkeypatch.delenv("WOMPI_EVENT_SECRET", raising=False)

    app = create_app("development")
    with app.app_context():
        db.create_all()
        Configuracion.obtener_o_crear()

    with app.test_client() as c:
        # POST sin csrf_token en formulario debe ser rechazado (400)
        res_sin_csrf = c.post("/login", data={"usuario": "admin_test", "contrasena": "clave_segura_test"})
        assert res_sin_csrf.status_code == 400

        # Webhook Wompi está exento de CSRF (@csrf.exempt)
        res_webhook = c.post(
            "/webhook/wompi",
            data=json.dumps({"event": "transaction.updated", "data": {"transaction": {"status": "PENDING"}}}),
            content_type="application/json",
        )
        assert res_webhook.status_code == 200

    with app.app_context():
        db.session.remove()
        db.engine.dispose()


def test_wompi_checksum_algorithm_types_and_no_secret_leak(client, monkeypatch, caplog):
    secreto_prueba = "evt_super_secreto_no_loguear_98765"
    monkeypatch.setenv("WOMPI_EVENT_SECRET", secreto_prueba)
    caplog.set_level("DEBUG", logger="inkflow.webhooks")

    # Tipos inválidos devuelven cadena vacía
    assert _calcular_checksum_wompi({}, secreto_prueba) == ""
    assert _calcular_checksum_wompi({"signature": "mal"}, secreto_prueba) == ""
    assert _calcular_checksum_wompi({"signature": {"properties": []}}, secreto_prueba) == ""
    assert _calcular_checksum_wompi({"signature": {"properties": [123]}, "data": {}, "timestamp": 1}, secreto_prueba) == ""
    assert _calcular_checksum_wompi({"signature": {"properties": ["transaction.id"]}, "data": "mal", "timestamp": 1}, secreto_prueba) == ""
    assert _calcular_checksum_wompi({"signature": {"properties": ["transaction.inexistente"]}, "data": {"transaction": {}}, "timestamp": 1}, secreto_prueba) == ""
    assert _calcular_checksum_wompi({"signature": {"properties": ["transaction.id"]}, "data": {"transaction": {"id": "tx1"}}, "timestamp": 1}, "") == ""

    client.post("/reservar", data={
        "nombre": "Laura", "email": "laura@test.com", "telefono": "3120001122",
        "idea": "Luna", "precio": "250000", "deposito": "75000",
        "fecha": "2099-12-27", "hora": "15:00",
    })
    with client.application.app_context():
        reserva_id = Reserva.query.filter_by(email="laura@test.com").first().id

    payload = {
        "event": "transaction.updated",
        "data": {
            "transaction": {
                "id": "tx_12345",
                "status": "APPROVED",
                "amount_in_cents": 7500000,
                "reference": f"reserva_{reserva_id}",
            }
        },
        "signature": {
            "properties": [
                "transaction.id",
                "transaction.status",
                "transaction.amount_in_cents",
            ],
            "checksum": "",
        },
        "timestamp": 1700000123,
    }
    esperado = hashlib.sha256(
        f"tx_12345APPROVED75000001700000123{secreto_prueba}".encode("utf-8")
    ).hexdigest()
    assert _calcular_checksum_wompi(payload, secreto_prueba) == esperado

    # Firma inválida en body -> 401 y NUNCA filtra el secreto ni prefijos
    payload["signature"]["checksum"] = "0" * 64
    res_bad = client.post("/webhook/wompi", json=payload)
    assert res_bad.status_code == 401
    assert secreto_prueba not in caplog.text
    assert secreto_prueba[:8] not in caplog.text
    assert "DEBUG Wompi" not in caplog.text
    assert "tx_12345APPROVED" not in caplog.text

    # Firma válida en body -> 200 y marca pagado
    payload["signature"]["checksum"] = esperado
    res_ok = client.post("/webhook/wompi", json=payload)
    assert res_ok.status_code == 200
    assert res_ok.get_json() == {"status": "success"}
    assert secreto_prueba not in caplog.text
    assert secreto_prueba[:8] not in caplog.text
    with client.application.app_context():
        assert db.session.get(Reserva, reserva_id).pagado is True


def test_wompi_webhook_idempotency_and_invalid_payloads(client, monkeypatch):
    monkeypatch.delenv("WOMPI_EVENT_SECRET", raising=False)
    monkeypatch.setenv("WOMPI_PUBLIC_KEY", "pub_test_12345")
    monkeypatch.setenv("WOMPI_INTEGRITY_SECRET", "test_integrity_secret")

    # Payload no-dict y referencias inválidas -> 400
    assert client.post("/webhook/wompi", data="[]", content_type="application/json").status_code == 400
    assert client.post(
        "/webhook/wompi",
        json={"event": "transaction.updated", "data": {"transaction": {"status": "APPROVED", "reference": "reserva_0"}}},
    ).status_code == 400
    assert client.post(
        "/webhook/wompi",
        json={"event": "transaction.updated", "data": {"transaction": {"status": "APPROVED", "reference": "saldo_reserva_abc"}}},
    ).status_code == 400
    assert client.post(
        "/webhook/wompi",
        json={"event": "transaction.updated", "data": {"transaction": {"status": "APPROVED", "reference": "total_reserva_-5"}}},
    ).status_code == 400

    # Crear reserva y probar URLs de saldo/total + idempotencia de depósito, saldo y total
    client.post("/reservar", data={
        "nombre": "Diego", "email": "diego@test.com", "telefono": "3112223344",
        "idea": "Daga", "precio": "300000", "deposito": "90000",
        "fecha": "2099-12-28", "hora": "16:00",
    })
    with client.application.app_context():
        reserva = Reserva.query.filter_by(email="diego@test.com").first()
        rid = reserva.id
        assert "reference=saldo_reserva_" in generar_url_wompi_saldo(reserva)
        assert "amount-in-cents=21000000" in generar_url_wompi_saldo(reserva)
        assert "reference=total_reserva_" in generar_url_wompi_total(reserva)
        assert "amount-in-cents=30000000" in generar_url_wompi_total(reserva)

    # 1) Depósito + reintento idempotente
    evt_dep = {"event": "transaction.updated", "data": {"transaction": {"status": "APPROVED", "reference": f"reserva_{rid}"}}}
    r1 = client.post("/webhook/wompi", json=evt_dep)
    assert r1.status_code == 200 and r1.get_json() == {"status": "success"}
    with patch.object(db.session, "commit") as mock_commit:
        r2 = client.post("/webhook/wompi", json=evt_dep)
        assert r2.status_code == 200 and r2.get_json().get("duplicate") is True
        assert not mock_commit.called

    # 2) Saldo + reintento idempotente
    evt_saldo = {"event": "transaction.updated", "data": {"transaction": {"status": "APPROVED", "reference": f"saldo_reserva_{rid}"}}}
    r3 = client.post("/webhook/wompi", json=evt_saldo)
    assert r3.status_code == 200 and r3.get_json() == {"status": "success"}
    with patch.object(db.session, "commit") as mock_commit:
        r4 = client.post("/webhook/wompi", json=evt_saldo)
        assert r4.status_code == 200 and r4.get_json().get("duplicate") is True
        assert not mock_commit.called

    # 3) Total sobre reserva ya pagada 100% -> no-op idempotente
    evt_total = {"event": "transaction.updated", "data": {"transaction": {"status": "APPROVED", "reference": f"total_reserva_{rid}"}}}
    with patch.object(db.session, "commit") as mock_commit:
        r5 = client.post("/webhook/wompi", json=evt_total)
        assert r5.status_code == 200 and r5.get_json().get("duplicate") is True
        assert not mock_commit.called


def test_auth_rate_limit_and_validations(client):
    # Validación de correo en reservas y esquema seguro en link de pago
    bad_email = client.post("/reservar", data={
        "nombre": "Test", "email": "no-es-correo", "telefono": "3001112233",
        "idea": "Estrella", "precio": "100000", "deposito": "30000",
        "fecha": "2099-12-29", "hora": "10:00",
    }, follow_redirects=True)
    assert "correo electrónico válido" in bad_email.get_data(as_text=True)

    # Bloqueo temporal después de 5 intentos fallidos de login
    for _ in range(5):
        res = client.post("/login", data={"usuario": "admin_test", "contrasena": "mal"}, follow_redirects=True)
    assert "bloqueado temporalmente" in res.get_data(as_text=True)

    # Aunque ahora envíe la clave correcta, sigue bloqueado
    res_blocked = client.post(
        "/login",
        data={"usuario": "admin_test", "contrasena": "clave_segura_test"},
        follow_redirects=True,
    )
    assert "Demasiados intentos fallidos" in res_blocked.get_data(as_text=True)


def test_panel_rejects_unsafe_payment_url_and_exports_saldo(client):
    client.post("/login", data={"usuario": "admin_test", "contrasena": "clave_segura_test"})
    bad_link = client.post(
        "/guardar-link-pago",
        data={"nequi": "", "link_pago": "javascript:alert(1)"},
        follow_redirects=True,
    )
    assert "URL válida" in bad_link.get_data(as_text=True)

    client.post("/reservar", data={
        "nombre": "Elena", "email": "elena@test.com", "telefono": "3003334455",
        "idea": "Mandala", "precio": "200000", "deposito": "60000",
        "fecha": "2099-12-29", "hora": "14:00",
    })
    csv_body = client.get("/exportar-csv").get_data(as_text=True)
    assert "Saldo Pagado" in csv_body
    txt_body = client.get("/exportar").get_data(as_text=True)
    assert "Saldo: Pendiente" in txt_body

