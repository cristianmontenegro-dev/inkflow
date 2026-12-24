# 🖋️ InkFlow v2.0 — Reservas, Flashes y Cobros para Tatuadores

> **Aplicación web modular de reservas, galería de flashes y cobros para tatuadores independientes.**  
> *Del primer trazo a tu primer cliente.*

[![Live Demo](https://img.shields.io/badge/Live_Demo-Visitar_App-e63946?style=for-the-badge&logo=render)](https://inkflow-fpcn.onrender.com)
![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.0-000000?style=for-the-badge&logo=flask&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-SQLAlchemy-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)
![Cloudinary](https://img.shields.io/badge/Cloudinary-Media_CDN-3448C5?style=for-the-badge&logo=cloudinary&logoColor=white)

## ¿Qué es InkFlow?

InkFlow es una aplicación web modular construida con Flask (**Application Factory + Blueprints**) para resolver el caos de gestionar citas por mensajes directos. Permite mostrar flashes en la nube, agendar citas sin duplicados de fecha/hora, cobrar **depósito (30%)**, **saldo restante (70%)** o **pago total (100%)** vía **Wompi (con firma de integridad SHA-256 y Webhook idempotente)**, **Nequi**, **Daviplata** y **WhatsApp**, y administrar el negocio desde un panel protegido.

> **Demo pública:** https://inkflow-fpcn.onrender.com  
> Desplegada en el plan gratuito de Render: puede tardar hasta 1 minuto en despertar tras inactividad. El endpoint `/health` confirma el estado de la app y la base de datos.

## Características principales (v2.0)

- **Arquitectura modular y persistencia real:** Application Factory (`create_app`), Blueprints (`publico`, `auth`, `panel`, `webhooks`, `billing`, `superadmin` — este último protegido como base reservada para evolución multi-tenant), **SQLAlchemy 2.0 + Flask-Migrate (Alembic)** listo para **PostgreSQL** en producción y **SQLite** en desarrollo/pruebas.
- **Pasarela Wompi con firma + webhook idempotente:** generación dinámica de links de pago (`&signature:integrity=` con SHA-256) para depósito (`reserva_ID`), saldo (`saldo_reserva_ID`) y total (`total_reserva_ID`). El endpoint `/webhook/wompi` verifica checksum con `hmac.compare_digest` y evita duplicar actualizaciones ante reintentos.
- **Pagos locales y cobro por WhatsApp:** soporte para **Nequi**, **Daviplata/Llave** y link externo (validado con esquema `http/https`) con copia en 1 clic, más mensajes de cobro prellenados para WhatsApp (oculta botones sin método o sin llave Wompi configurada).
- **Galería de flash interactiva:** subida de imágenes a **Cloudinary** con validación de extensión (`png`, `jpg`, `jpeg`, `webp`), límite de 5 MB, vista ampliada *Lightbox* y pre-llenado del diseño en el formulario.
- **Sistema de reservas inteligente:** cálculo automático del 30% de depósito, validación de correo/fecha/hora, bloqueo de fechas pasadas y prevención de horarios duplicados en estado pendiente.
- **Alertas por Telegram:** notificación instantánea al chat del tatuador cuando entra una reserva nueva (si `TELEGRAM_TOKEN` y `TELEGRAM_CHAT_ID` están configurados; si faltan, no rompe el flujo).
- **Panel de administrador:** métricas en tiempo real, búsqueda y filtro por fecha, botones `POST` seguros con CSRF, **Chart.js 4.4.1** para ingresos en COP, historial, seguimiento de `saldo_pagado`, modo oscuro y exportación a **CSV (UTF-8 BOM)** y `.txt`.
- **Portal de cliente (`/mi-perfil`):** verificación dual (correo + WhatsApp), teléfono enmascarado (`•••• 1966`), bloqueo tras 5 intentos fallidos, estado `ABONO OK` / `PAGADO 100%` y barra de progreso de lealtad.
- **Operación y respaldos:** endpoint `/health` con verificación de BD (`America/Bogota`), scripts para migrar copia SQLite → ORM y backup/restore JSON (`docs/BACKUPS.md`), `Dockerfile`, `docker-compose.yml` y CI en GitHub Actions.
- **Manejo de errores con marca:** páginas personalizadas para `403`, `404`, `405` y `500`, y notificaciones unificadas con `_flash.html`.

> **Nota de alcance real:** `superadmin` actualmente es un endpoint protegido (`403` sin sesión, respuesta JSON `disponible_en_fase_2` con sesión) y `billing` expone `/billing/estado` y `/billing/pagar/<id>` (redirección al checkout de depósito de Wompi). La gestión de múltiples tatuadores/suscripciones SaaS aún no está implementada en código.

## Capturas de pantalla

### Login de administrador
<img src="./admin.png" alt="Pantalla de login de InkFlow" width="850">

### Panel de administrador
<img src="./admin.png" alt="Panel de administrador de InkFlow" width="850">

El panel administrativo (protegido en `/login`) incluye:

- **Resumen del negocio:** citas pendientes, tatuajes completados, ingresos totales en COP y lista VIP.
- **Historial de ingresos:** gráfica interactiva con Chart.js.
- **Búsqueda y filtro por fecha** de citas.
- **Gestión de cada cita:** diseño elegido, fecha/hora, datos de contacto, desglose de **Total / Depósito (30%) / Saldo / Pagado**, barra de progreso y acciones seguras por `POST` (editar, completar, eliminar).
- **Exportación** de datos a Excel (`.csv` UTF-8 BOM) y `.txt`.
- **Gestión de flashes:** subida de nuevos diseños a Cloudinary y eliminación desde la galería.
- **Modo oscuro** y cierre de sesión seguro.

## Cómo funciona

### Flujo del cliente
1. Entra a la landing y ve los flashes disponibles.
2. Selecciona un diseño y agenda una fecha.
3. El sistema calcula el 30% de depósito, bloquea fechas pasadas y evita horarios duplicados.
4. Paga con Wompi (link con firma SHA-256 y webhook) o con Nequi / Daviplata / WhatsApp.
5. Recibe confirmación y puede consultar su perfil en `/mi-perfil`.

### Flujo del administrador
1. Entra a `/login` con credenciales privadas.
2. Consulta el resumen de citas e ingresos en el panel.
3. Busca o filtra reservas por fecha.
4. Gestiona pagos, estados y elimina registros mediante formularios `POST` con CSRF.
5. Sube nuevos flashes a la galería y exporta el historial a CSV/TXT.
6. Recibe alertas por Telegram cuando entra una reserva nueva.

## Arquitectura y Estructura del Proyecto

```text
inkflow/
├── App.py                     # Punto de entrada WSGI (gunicorn App:app) y arranque local
├── app_factory.py             # Application Factory (create_app), seguridad y errores
├── config.py                  # Configuraciones development, testing y production
├── extensions.py              # Instancias globales: db, migrate, csrf
├── models/                    # Modelos ORM SQLAlchemy (Reserva, Configuracion, Flash, Resena, Suscriptor)
├── blueprints/
│   ├── publico.py             # /, /reservar, /mi-perfil, /dejar-resena, /suscribirse, /health
│   ├── auth.py                # /login (bloqueo tras 5 intentos + session.clear()), /logout
│   ├── panel.py               # /admin, /editar, /completar, /pagar_deposito, /borrar, exports, flashes, config
│   ├── webhooks.py            # /webhook/wompi (checksum SHA-256 + idempotencia)
│   ├── billing.py             # /billing/estado, /billing/pagar/<id>
│   └── superadmin.py          # /superadmin/ (stub protegido reservado para multi-tenant)
├── services/
│   ├── pagos.py               # Firma SHA-256 Wompi, URLs depósito/saldo/total, mensajes WhatsApp
│   ├── almacenamiento.py      # Validación de extensión y carga segura a Cloudinary
│   ├── notificaciones.py      # Alertas a Telegram Bot API
│   └── tiempo.py              # Utilidades en zona horaria America/Bogota
├── migrations/                # Migraciones Alembic (esquema inicial + saldo_pagado)
├── scripts/                   # migrar_sqlite_a_db.py, backup_db.py, restore_db.py
├── templates/                 # Vistas Jinja2 + _flash.html + 403/404/405/500
├── static/                    # styles.css y js/main.js
├── tests/test_app.py          # Suite Pytest (rutas, Wompi, idempotencia, auth, CSRF, backup)
├── docs/BACKUPS.md            # Procedimiento de respaldo y restauración
├── Dockerfile                 # Imagen Python 3.11-slim + Flask db upgrade + Gunicorn
├── docker-compose.yml         # Entorno local con PostgreSQL 16
<<<<<<< HEAD
└── .github/workflows/ci.yml   # CI: Ruff (sintaxis/bugs) + Pytest en Python 3.11
```

### Flujo de una Reserva y Pago

```text
Cliente (/) → POST /reservar (validaciones + CSRF)
  → Guarda Reserva (pagado=False, saldo_pagado=False) + Alerta Telegram
  → Muestra Nequi/Daviplata o link Wompi firmado (SHA-256: referencia + centavos + COP + secret)
  → Panel (/admin): tatuador envía link por WhatsApp (depósito 30%, saldo 70% o total 100%)
      └─ o marca depósito manualmente vía POST /pagar_deposito/<id>
  → Wompi envía POST /webhook/wompi (exento de CSRF, validado por checksum SHA-256)
      → Valida firma con hmac.compare_digest
      → Actualiza pagado / saldo_pagado de forma idempotente (reintentos devuelven 200 duplicate=True)
```

## Decisiones Técnicas y Trade-offs

1. **Application Factory + Blueprints (`publico`, `auth`, `panel`, `webhooks`, `billing`, `superadmin`)**: Separa responsabilidades, facilita crear apps aisladas en `pytest` y evita importaciones circulares. *Trade-off:* añade más archivos que un solo `App.py`, pero mejora mantenibilidad y pruebas.
2. **Wompi con firma SHA-256 + Webhook idempotente**: Nunca se confía en la redirección del navegador para confirmar pagos; el monto se firma en servidor y el estado real cambia solo al validar `X-Event-Checksum` / `signature.checksum` con `hmac.compare_digest`. Si Wompi reintenta un evento, la ruta verifica si las banderas ya están en `True` y no duplica escrituras. *Trade-off:* exige configurar y rotar `WOMPI_INTEGRITY_SECRET` y `WOMPI_EVENT_SECRET`.
3. **SQLite en desarrollo/tests + PostgreSQL en producción vía SQLAlchemy/Alembic**: Permite clonar y correr pruebas al instante sin instalar un motor de BD externo, manteniendo migraciones versionadas compatibles con PostgreSQL (Render/Neon) donde el disco efímero arriesga perder archivos SQLite. *Trade-off:* hay que probar diferencias de tipos/secuencias al migrar con `scripts/migrar_sqlite_a_db.py`.
4. **Cloudinary para media + CSRF global (`Flask-WTF`)**: Delegar las imágenes a Cloudinary evita perder archivos en deploys con sistema de archivos efímero y reduce carga en Gunicorn. El CSRF global protege todos los formularios `POST` y solo `/webhook/wompi` usa `@csrf.exempt` porque se autentica con firma criptográfica. *Trade-off:* requiere credenciales externas para subir flashes.

## Stack Tecnológico

- **Backend**: Python 3.11+ (CI/Docker en 3.11; probado localmente hasta 3.14), Flask 3.0, Flask-SQLAlchemy, Flask-Migrate, SQLAlchemy 2.0.x, Flask-WTF (CSRF), Gunicorn
- **Base de Datos**: PostgreSQL (producción) / SQLite (desarrollo y pruebas)
- **Frontend**: HTML5, CSS3, JavaScript, Jinja2, Chart.js 4.4.1
- **Integraciones**: Wompi (Checkout + Webhooks), Cloudinary, Telegram Bot API (`requests`), WhatsApp
- **Testing & CI**: Pytest, Ruff, GitHub Actions, Docker Compose
- **Despliegue**: Render

## Seguridad Implementada

- **Protección CSRF (`Flask-WTF`)**: Activa en todos los formularios `POST` (`WTF_CSRF_ENABLED = False` únicamente en `TestingConfig`), con `@csrf.exempt` exclusivo para `/webhook/wompi` (autenticado por firma SHA-256).
- **Rutas mutables solo por `POST`**: `/completar/<id>`, `/pagar_deposito/<id>`, `/borrar/<id>` y `/borrar_flash/<id>` rechazan peticiones `GET` (`405`).
- **Cero secretos en código ni en logs**: En producción (`FLASK_ENV=production`) es obligatorio definir `SECRET_KEY` y `DATABASE_URL`; los logs de webhooks no imprimen secretos, prefijos ni cadenas firmadas.
- **Autenticación y validaciones**: `session.clear()` al iniciar sesión (mitiga fijación de sesión), `secrets.compare_digest` en credenciales, bloqueo temporal tras 5 intentos fallidos tanto en `/login` (5 min) como en `/mi-perfil` (10 min), y validación de esquema `http/https` en `link_pago`.
- **Cabeceras y cookies**: `HttpOnly`, `SameSite=Lax`, `Secure` en producción, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY` y `Referrer-Policy`.

## Capturas de Pantalla

### Panel de Administrador (Filtros, Reservas y Gráfico)
![Panel de Administrador](./admin.png)

*(Nota: la captura de la vista pública no está incluida en este repositorio; se evita enlazar imágenes externas temporales.)*

## Cómo ejecutar este proyecto localmente

1. **Clona el repositorio:**
   ```bash
   git clone https://github.com/cristianmontenegro-dev/inkflow.git
   cd inkflow
   ```
   *(Si clonaste o renombraste la carpeta localmente como `inflow-python`, entra en esa carpeta.)*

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
   *(Para lint local opcional: `pip install ruff`.)*

4. **Configura tus variables de entorno:**
   Copia `.env.example` a `.env` y completa tus propios valores (sin subir `.env` al repositorio). Genera `SECRET_KEY` con:
   ```bash
   python -c "import secrets; print(secrets.token_hex(32))"
   ```

5. **Aplica las migraciones de Alembic (vía Flask-Migrate):**
   ```bash
   python -m flask --app App db upgrade
   ```
   *(Nota: `migrations/env.py` utiliza `current_app` de Flask-Migrate, por lo que las migraciones se ejecutan mediante Flask CLI en lugar de `alembic` independiente.)*

6. **Arranca la aplicación:**
   ```bash
   python App.py
   ```
   *(O levanta Flask + PostgreSQL 16 con `docker compose up --build`.)*

7. **Abre en tu navegador:**
   - Landing pública: `http://localhost:5000`
   - Panel de administrador: `http://localhost:5000/login`
   - Portal de cliente: `http://localhost:5000/mi-perfil`
   - Salud del sistema: `http://localhost:5000/health`

8. **Ejecuta pruebas y lint:**
   ```bash
   ruff check App.py app_factory.py config.py extensions.py models/ blueprints/ services/ scripts/ tests/ --select E9,F63,F7,F82
   python -m pytest -v
   ```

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

- **Build Command:** `pip install -r requirements.txt && python -m flask --app App db upgrade`
- **Start Command:** `gunicorn App:app` (definido en `Procfile`)
- **Webhook en Wompi:** Configura `https://inkflow-fpcn.onrender.com/webhook/wompi` en tu panel de Wompi (Eventos) junto con `WOMPI_EVENT_SECRET`.
- **Backups:** Consulta [docs/BACKUPS.md](./docs/BACKUPS.md) para respaldar y restaurar datos en JSON o `pg_dump`.

## Mi rol / Colaboración con IA

Soy Cristian Montenegro, estudiante de desarrollo de software y autor del proyecto InkFlow. Utilicé asistentes de IA como apoyo para acelerar la refactorización modular, auditar el código y ampliar la suite de pruebas; sin embargo, la revisión de seguridad, la validación funcional y el criterio técnico se verificaron sobre el repositorio real:

- **Detección y corrección de fuga en logs**: Se identificó y eliminó un log de depuración en `blueprints/webhooks.py` que exponía prefijos de `WOMPI_EVENT_SECRET` y la cadena concatenada usada para firmar, además de prefijos de checksums en advertencias.
- **Endurecimiento de webhooks y pagos**: Se validaron tipos y campos requeridos en `_calcular_checksum_wompi`, comparación en tiempo constante con `hmac.compare_digest`, rechazo de referencias no positivas/malformadas (`400`) y no-op idempotente para reintentos de depósito, saldo y pago total.
- **Auditoría de arranque y seguridad de formularios**: Se corrigieron `models/__init__.py` (contenía una importación incompleta con `SyntaxError`) y `services/__init__.py` (sobrescrito con el contenido del paquete de modelos), se añadió mitigación de fijación de sesión y límite de intentos en `/login`, validación de URLs `http/https` para enlaces de pago y tests automatizados que verifican que ningún secreto aparezca en logs.
=======
└── .github/workflows/ci.yml   # CI: Ruff (sintaxis/bugs) + Pytest en Python 3.11
>>>>>>> ea1a1b6e873bc6d3d6e7f799f519e484a9b3c6d2
