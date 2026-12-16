# 🖋️ InkFlow v2.0 — Reservas, Flashes y Cobros para Tatuadores

> **El sistema SaaS de reservas, galería y cobros para tatuadores independientes.**  
> *Del primer trazo a tu primer cliente.*

[![Live Demo](https://img.shields.io/badge/Live_Demo-Visitar_App-e63946?style=for-the-badge&logo=render)](https://inkflow-fpcn.onrender.com)
![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.0-000000?style=for-the-badge&logo=flask&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-SQLAlchemy-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)
![Cloudinary](https://img.shields.io/badge/Cloudinary-Media_CDN-3448C5?style=for-the-badge&logo=cloudinary&logoColor=white)

## ¿Qué es InkFlow?

InkFlow es una aplicación web modular construida con Flask (**Application Factory + Blueprints**) para resolver el caos de gestionar citas por Instagram DMs. Permite mostrar flashes en la nube, agendar citas sin solapamientos, cobrar depósitos vía **Wompi (con firma de integridad SHA-256 y Webhook automático)**, **Nequi**, **Daviplata** y **WhatsApp**, y administrar el negocio desde un panel protegido.

## Características Principales (v2.0)

- **Arquitectura Modular y Persistencia Real**: Application Factory (`create_app`), Blueprints (`publico`, `auth`, `panel`, `webhooks`, `billing`, `superadmin`), **SQLAlchemy + Flask-Migrate (Alembic)** listo para **PostgreSQL** en producción.
- **Pasarela Wompi con Firma + Webhook**: Generación dinámica de links de pago (`&signature:integrity=` con SHA-256) y endpoint `/webhook/wompi` para confirmar depósitos automáticamente al aprobarse la transacción.
- **Pagos Locales y Cobro por WhatsApp**: Soporte para **Nequi**, **Daviplata/Llave** y link externo con copia en 1 clic, más mensaje de cobro prellenado para WhatsApp.
- **Galería de Flash Interactiva**: Subida de imágenes a **Cloudinary** con vista ampliada *Lightbox* y pre-llenado de diseño en el formulario.
- **Sistema de Reservas Inteligente**: Cálculo automático del 30% de depósito, bloqueo de fechas pasadas y prevención de horarios duplicados.
- **Alertas por Telegram**: Notificación instantánea al chat del tatuador cuando entra una reserva nueva.
- **Panel de Administrador**: Búsqueda avanzada, filtro por fecha, botones `POST` seguros con CSRF, **Chart.js 4.4.1** para ingresos en COP, historial y exportación a **Excel (`.csv` UTF-8 BOM)** y `.txt`.
- **Portal de Cliente (`/mi-perfil`)**: Verificación dual (correo + WhatsApp), teléfono enmascarado (`•••• 1966`), límite de 5 intentos y barra de progreso de lealtad.
- **Manejo de Errores con Marca**: Páginas personalizadas para `403`, `404`, `405` y `500`, y notificaciones unificadas con `_flash.html`.

## Stack Tecnológico

- **Backend**: Python, Flask, Flask-SQLAlchemy, Flask-Migrate, Flask-WTF (CSRF), Gunicorn
- **Base de Datos**: PostgreSQL (producción) / SQLite (desarrollo y pruebas)
- **Frontend**: HTML5, CSS3, JavaScript, Jinja2, Chart.js 4.4.1
- **Integraciones**: Wompi (Checkout + Webhooks), Cloudinary, Telegram Bot API (`requests`), WhatsApp
- **Testing & CI**: Pytest, Ruff, GitHub Actions, Docker Compose
- **Despliegue**: Render

## Seguridad Implementada

- **Protección CSRF (`Flask-WTF`)**: Activa en todos los formularios `POST` (`WTF_CSRF_ENABLED = False` únicamente en `TestingConfig`), con `@csrf.exempt` exclusivo para `/webhook/wompi` (autenticado por firma SHA-256).
- **Rutas mutables solo por `POST`**: `/completar/<id>`, `/pagar_deposito/<id>`, `/borrar/<id>` y `/borrar_flash/<id>` rechazan peticiones `GET` (`405`).
- **Variables de entorno estrictas**: En producción (`FLASK_ENV=production`) es obligatorio definir `SECRET_KEY` y `DATABASE_URL`; ninguna credencial vive en el código.
- **Cabeceras y sesiones seguras**: `HttpOnly`, `SameSite=Lax`, `Secure` en producción, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY` y `Referrer-Policy`.

## Capturas de Pantalla

### Página de Inicio y Reservas
![Home](./home.png)

### Panel de Administrador (Filtro y Reservas)
![Admin](./admin.png)

## Cómo ejecutar este proyecto localmente

1. **Clona el repositorio:**
   ```bash
   git clone https://github.com/cristianmontenegro-dev/inkflow.git
   cd inkflow
   ```

2. **Crea y activa un entorno virtual (`venv`):**
   - **Windows (CMD):**
     ```cmd
     python -m venv venv
     venv\Scripts\activate.bat
     ```
   - **Windows (PowerShell):**
     ```powershell
     python -m venv venv
     .\venv\Scripts\Activate.ps1
     ```
   - **Mac / Linux:**
     ```bash
     python3 -m venv venv
     source venv/bin/activate
     ```

3. **Instala las dependencias:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configura tus variables de entorno:**
   Copia `.env.example` a `.env` y completa tus claves. Genera `SECRET_KEY` con:
   ```bash
   python -c "import secrets; print(secrets.token_hex(32))"
   ```

5. **Aplica migraciones y arranca la aplicación:**
   ```bash
   python -m flask --app App db upgrade
   python App.py
   ```
   *(También puedes levantar Flask + PostgreSQL 16 con `docker compose up --build`.)*

6. **Abre en tu navegador:**
   - Landing pública: `http://localhost:5000`
   - Panel de administrador: `http://localhost:5000/login`
   - Salud del sistema: `http://localhost:5000/health`

## Variables de Entorno

| Variable | Descripción | Obligatoria |
| :--- | :--- | :---: |
| `SECRET_KEY` | Clave secreta para sesiones y CSRF de Flask | Sí |
| `DATABASE_URL` | URL de conexión PostgreSQL (`postgresql://...`) | Sí (en prod) |
| `ADMIN_USER` | Usuario para `/login` y `/admin` | Sí |
| `ADMIN_PASS` | Contraseña del administrador | Sí |
| `CLOUDINARY_CLOUD_NAME` | Cloud Name de Cloudinary | Sí (para flashes) |
| `CLOUDINARY_API_KEY` | API Key de Cloudinary | Sí (para flashes) |
| `CLOUDINARY_API_SECRET` | API Secret de Cloudinary | Sí (para flashes) |
| `WOMPI_PUBLIC_KEY` | Llave pública de Wompi (`pub_test_...` / `pub_prod_...`) | No (para Wompi) |
| `WOMPI_INTEGRITY_SECRET` | Secreto de integridad SHA-256 de Wompi | No (para Wompi) |
| `WOMPI_EVENT_SECRET` | Secreto de eventos para validar Webhooks de Wompi | Sí (con Wompi en prod) |
| `TELEGRAM_TOKEN` | Token del bot obtenido con `@BotFather` | No (recomendada) |
| `TELEGRAM_CHAT_ID` | ID del chat de Telegram para alertas | No (recomendada) |
| `DATABASE_PATH` | Ruta SQLite local si no hay `DATABASE_URL` | No |
| `FLASK_ENV` | `development`, `testing` o `production` | No |
| `FLASK_DEBUG` | `true` solo en local; `false` en producción | No |
| `PORT` | Puerto HTTP del servidor (por defecto `5000`) | No |

## Despliegue en Render

- **Build Command:** `pip install -r requirements.txt && flask db upgrade` *(o `python -m flask --app App db upgrade`)*
- **Start Command:** `gunicorn App:app` (definido en `Procfile`)
- **Webhook en Wompi:** Configura la URL `https://inkflow-fpcn.onrender.com/webhook/wompi` en tu panel de Wompi (Eventos) junto con `WOMPI_EVENT_SECRET`.

## Pruebas Automatizadas

```bash
python -m pytest -v
```
