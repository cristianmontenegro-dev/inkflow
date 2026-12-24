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
<img src="https://github.com/user-attachments/assets/09d613d0-6d43-4042-85bf-44d3e937794b" alt="Panel de administrador de InkFlow" width="850">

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
└── .github/workflows/ci.yml   # CI: Ruff (sintaxis/bugs) + Pytest en Python 3.11
