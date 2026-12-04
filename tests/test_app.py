import os
import sys
from unittest.mock import patch
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture
def client(tmp_path, monkeypatch):
    db_file = tmp_path / "test_inkflow.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    monkeypatch.setenv("ADMIN_USER", "admin_test")
    monkeypatch.setenv("ADMIN_PASS", "clave_segura_test")
    monkeypatch.setenv("SECRET_KEY", "test-secret-key")
    monkeypatch.delenv("TELEGRAM_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)

    import App
    App.DB_PATH = str(db_file)
    App.init_db()
    App.app.config["TESTING"] = True
    App.app.config["SESSION_COOKIE_SECURE"] = False
    with App.app.test_client() as test_client:
        yield test_client


def test_public_pages_and_404(client):
    assert client.get("/").status_code == 200
    assert client.get("/login").status_code == 200
    assert client.get("/mi-perfil").status_code == 200
    assert client.get("/dejar-resena").status_code == 200
    assert client.get("/ruta-inexistente-404").status_code == 404


def test_admin_requires_login_and_login_flow(client):
    res = client.get("/admin", follow_redirects=False)
    assert res.status_code == 302
    assert "/login" in res.headers["Location"]

    bad = client.post("/login", data={"usuario": "admin_test", "contrasena": "wrong"}, follow_redirects=True)
    assert "incorrectos" in bad.get_data(as_text=True)

    ok = client.post("/login", data={"usuario": "admin_test", "contrasena": "clave_segura_test"}, follow_redirects=True)
    assert ok.status_code == 200
    assert "Panel de Administrador" in ok.get_data(as_text=True)

    # Si ya hay sesión, /login redirige a /admin
    already = client.get("/login", follow_redirects=False)
    assert already.status_code == 302
    assert "/admin" in already.headers["Location"]


def test_reservar_validations_and_telegram(client):
    # Reserva en el pasado
    past = client.post("/reservar", data={
        "nombre": "Ana", "email": "ana@test.com", "telefono": "3001112233",
        "idea": "Rosa", "precio": "100000", "deposito": "30000",
        "fecha": "2020-01-01", "hora": "10:00"
    }, follow_redirects=True)
    assert "pasado" in past.get_data(as_text=True)

    # Depósito mayor al total
    over = client.post("/reservar", data={
        "nombre": "Ana", "email": "ana@test.com", "telefono": "3001112233",
        "idea": "Rosa", "precio": "100000", "deposito": "150000",
        "fecha": "2099-11-20", "hora": "10:00"
    }, follow_redirects=True)
    assert "no puede ser mayor" in over.get_data(as_text=True)

    # Reserva válida + alerta Telegram sin credenciales no rompe
    ok = client.post("/reservar", data={
        "nombre": "Carlos", "email": "carlos@test.com", "telefono": "3001234567",
        "idea": "Lobo", "precio": "300000", "deposito": "90000",
        "fecha": "2099-12-10", "hora": "15:00"
    }, follow_redirects=True)
    assert "Cita Pre-Agendada" in ok.get_data(as_text=True)

    # Doble reserva en mismo horario
    dup = client.post("/reservar", data={
        "nombre": "Luis", "email": "luis@test.com", "telefono": "3009998877",
        "idea": "Aguila", "precio": "250000", "deposito": "70000",
        "fecha": "2099-12-10", "hora": "15:00"
    }, follow_redirects=True)
    assert "ya está reservado" in dup.get_data(as_text=True)


def test_telegram_called_when_configured(client, monkeypatch):
    monkeypatch.setenv("TELEGRAM_TOKEN", "fake-token")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "99999")
    with patch("App.requests.post") as mock_post:
        res = client.post("/reservar", data={
            "nombre": "Sofia", "email": "sofia@test.com", "telefono": "3102223344",
            "idea": "Mariposa", "precio": "200000", "deposito": "60000",
            "fecha": "2099-12-11", "hora": "11:00"
        }, follow_redirects=True)
        assert res.status_code == 200
        assert mock_post.called


def test_post_only_routes_block_get_and_work_with_post(client):
    client.post("/login", data={"usuario": "admin_test", "contrasena": "clave_segura_test"})
    client.post("/reservar", data={
        "nombre": "Marta", "email": "marta@test.com", "telefono": "3204445566",
        "idea": "Sol", "precio": "180000", "deposito": "50000",
        "fecha": "2099-12-15", "hora": "16:00"
    })

    # GET a /borrar/1 debe ser bloqueado por 405 -> redirect con aviso
    get_del = client.get("/borrar/1", follow_redirects=True)
    assert "no permitida" in get_del.get_data(as_text=True)

    # POST a pagar_deposito y completar funcionan
    pay = client.post("/pagar_deposito/1", follow_redirects=True)
    assert "confirmado" in pay.get_data(as_text=True)

    done = client.post("/completar/1", follow_redirects=True)
    assert "completado" in done.get_data(as_text=True)
    assert "Chart" in done.get_data(as_text=True)

    # Exportaciones TXT y CSV
    assert client.get("/exportar").status_code == 200
    csv_res = client.get("/exportar-csv")
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.content_type

    # Borrar por POST
    post_del = client.post("/borrar/1", follow_redirects=True)
    assert "eliminada" in post_del.get_data(as_text=True)


def test_mi_perfil_double_verification_and_rate_limit(client):
    client.post("/reservar", data={
        "nombre": "Andres", "email": "andres@test.com", "telefono": "3157778899",
        "idea": "Fenix", "precio": "400000", "deposito": "120000",
        "fecha": "2099-12-22", "hora": "13:00"
    })

    # Correo correcto + teléfono incorrecto no entra
    wrong = client.post("/mi-perfil", data={"email": "andres@test.com", "telefono": "3000000000"})
    assert "No encontramos reservas con esos datos" in wrong.get_data(as_text=True)
    assert "Fenix" not in wrong.get_data(as_text=True)

    # Ambos correctos entra y oculta teléfono completo
    ok = client.post("/mi-perfil", data={"email": "andres@test.com", "telefono": "3157778899"})
    html_ok = ok.get_data(as_text=True)
    assert "Fenix" in html_ok
    assert "8899" in html_ok
    assert "3157778899" not in html_ok

    # 5 intentos fallidos bloquean
    for _ in range(5):
        blocked = client.post("/mi-perfil", data={"email": "andres@test.com", "telefono": "3000000001"})
    assert "Superaste el límite de intentos" in blocked.get_data(as_text=True)
