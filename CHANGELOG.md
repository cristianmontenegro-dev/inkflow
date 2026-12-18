# 📜 Changelog — InkFlow

Todos los cambios notables de este proyecto se documentan aquí, siguiendo [Keep a Changelog](https://keepachangelog.com/es-ES/1.0.0/) y [Semantic Versioning](https://semver.org/).

## [2.0.0] - 2026-12-16
### 🏗️ Arquitectura y Persistencia
- Reestructuración modular a **Application Factory (`create_app`)** y **Blueprints** (`publico`, `auth`, `panel`, `webhooks`, `billing`, `superadmin`).
- Migración de `sqlite3` directo a **SQLAlchemy + Flask-Migrate (Alembic)** compatible con **PostgreSQL** en producción.
- Scripts de migración desde SQLite (`scripts/migrar_sqlite_a_db.py`), respaldos/restauración (`scripts/backup_db.py`, `scripts/restore_db.py`) y soporte **Docker Compose**.

### 💳 Pasarela Wompi y Seguridad
- Generación de links de pago **Wompi** con firma de integridad **SHA-256** (`generar_firma_integridad` y `generar_url_wompi`).
- Endpoint `/webhook/wompi` con validación de autenticidad y confirmación automática (`reserva.pagado = True`) para transacciones `APPROVED`.
- Protección **CSRF (`Flask-WTF`)** en todos los formularios `POST` del sitio (con `@csrf.exempt` exclusivo para el webhook).
- Limpieza de plantillas a atributos ORM limpios, formulario `POST` con CSRF para el botón Manual (`/pagar_deposito/<id>`) y páginas de error `403`, `404`, `405` y `500`.

## [1.3.0] - 2026-12-03
### 🛡️ Seguridad y Refactor
- Lectura estricta de secretos desde variables de entorno, rutas `POST`-only y protección de `/mi-perfil`.
- Alertas por Telegram, Chart.js `4.4.1`, `_flash.html` unificado, Pytest y GitHub Actions CI.

## [1.2.0] - 2026-11-30
### ✨ Agregado
- Métodos de pago locales (**Nequi**, **Daviplata/Llave** y **Link de Pago**), Lightbox de flashes y exportación `.csv`.

## [1.1.0] - 2026-11-27
### 🎨 Diseño
- Plantilla base `base.html`, diseño v3.0, modo claro/oscuro y barra de lealtad.

## [1.0.0] - 2026-11-19
### 🎉 Lanzamiento Inicial (MVP)
- CRUD de reservas, galería con Cloudinary, panel admin y despliegue en Render.
