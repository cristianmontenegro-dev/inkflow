# 📜 Changelog — InkFlow

Todos los cambios notables de este proyecto se documentan aquí, siguiendo [Keep a Changelog](https://keepachangelog.com/es-ES/1.0.0/) y [Semantic Versioning](https://semver.org/).

## [Unreleased]
### 🚀 Planeado
- Migración a PostgreSQL con Flask-SQLAlchemy y Alembic para persistencia en producción.
- Tokens CSRF con Flask-WTF y Webhooks automáticos de Wompi/MercadoPago.

## [1.3.0] - 2026-12-03
### 🛡️ Seguridad y Refactor
- Eliminación de credenciales y secretos hardcodeados en `App.py`; lectura estricta desde variables de entorno.
- Rutas mutables (`/completar`, `/pagar_deposito`, `/borrar`, `/borrar_flash`) restringidas a `POST` únicamente + manejador `405` y formularios `<form method="POST">` en templates.
- Protección de `/mi-perfil` con doble validación (correo + teléfono), límite de 5 intentos fallidos por 10 minutos y enmascarado de teléfono (`•••• 1966`).
- Cabeceras de seguridad HTTP (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`) y cookies de sesión seguras.

### ✨ Agregado
- Alertas instantáneas por **Telegram** al recibir una nueva reserva.
- Gráfico de ingresos con **Chart.js 4.4.1**, formato en COP, tooltip oscuro y estado vacío controlado.
- Sistema unificado de notificaciones en `templates/_flash.html` con auto-cierre a 6 segundos.
- Suite de pruebas automatizadas con **Pytest** (`tests/test_app.py`) y pipeline CI en **GitHub Actions**.
- Plantilla `.env.example`, `CONTRIBUTING.md`, `CHANGELOG.md` y documentación ampliada.

## [1.2.0] - 2026-11-30
### ✨ Agregado
- Métodos de pago locales (**Nequi**, **Daviplata/Llave** y **Link de Pago**) con copia en 1 clic.
- Galería de flashes con Lightbox y reserva pre-llenada.
- Exportación financiera a **Excel (`.csv` UTF-8 BOM)** y buscador en `/admin`.

## [1.1.0] - 2026-11-27
### 🎨 Diseño
- Plantilla base `base.html`, diseño v3.0, modo claro/oscuro y barra de lealtad.

## [1.0.0] - 2026-11-19
### 🎉 Lanzamiento Inicial (MVP)
- CRUD de reservas, galería con Cloudinary, panel admin y despliegue en Render.
