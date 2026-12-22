# 🖋️ InkFlow v2.0 — Reservas, Flashes y Cobros para Tatuadores

> **El sistema SaaS de reservas, galería y cobros para tatuadores independientes.**  
> *Del primer trazo a tu primer cliente.*

[![Live Demo](https://img.shields.io/badge/Live_Demo-Visitar_App-e63946?style=for-the-badge&logo=render)](https://inkflow-fpcn.onrender.com)
![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.0-000000?style=for-the-badge&logo=flask&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-SQLAlchemy-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)
![Cloudinary](https://img.shields.io/badge/Cloudinary-Media_CDN-3448C5?style=for-the-badge&logo=cloudinary&logoColor=white)

<img src="./home.png" alt="Pantalla de inicio de InkFlow" width="850">

## ¿Qué es InkFlow?

InkFlow es una aplicación web modular construida con Flask (**Application Factory + Blueprints**) para resolver el caos de gestionar citas por Instagram DMs. Permite mostrar flashes en la nube, agendar citas sin solapamientos, cobrar depósitos vía **Wompi (con firma de integridad SHA-256 y Webhook automático)**, **Nequi**, **Daviplata** y **WhatsApp**, y administrar el negocio desde un panel protegido.

> **Demo pública:** https://inkflow-fpcn.onrender.com  
> Desplegada en el plan gratuito de Render: puede tardar hasta 1 minuto en despertar tras inactividad. El endpoint `/health` confirma el estado de la app y la base de datos.

## Características principales (v2.0)

- **Arquitectura modular y persistencia real:** Application Factory (`create_app`), Blueprints (`publico`, `auth`, `panel`, `webhooks`, `billing`, `superadmin`), **SQLAlchemy + Flask-Migrate (Alembic)** listo para **PostgreSQL** en producción.
- **Pasarela Wompi con firma + webhook:** generación dinámica de links de pago (`&signature:integrity=` con SHA-256) y endpoint `/webhook/wompi` para confirmar depósitos automáticamente al aprobarse la transacción.
- **Pagos locales y cobro por WhatsApp:** soporte para **Nequi**, **Daviplata/Llave** y link externo con copia en 1 clic, más mensaje de cobro prellenado para WhatsApp.
- **Galería de flash interactiva:** subida de imágenes a **Cloudinary** con vista ampliada *Lightbox* y pre-llenado de diseño en el formulario.
- **Sistema de reservas inteligente:** cálculo automático del 30% de depósito, bloqueo de fechas pasadas y prevención de horarios duplicados.
- **Alertas por Telegram:** notificación instantánea al chat del tatuador cuando entra una reserva nueva.
- **Panel de administrador:** métricas en tiempo real, búsqueda avanzada, filtro por fecha, botones `POST` seguros con CSRF, **Chart.js 4.4.1** para ingresos en COP, historial y exportación a **CSV (UTF-8 BOM)** y `.txt`.
- **Portal de cliente (`/mi-perfil`):** verificación dual (correo + WhatsApp), teléfono enmascarado (`•••• 1966`), límite de 5 intentos y barra de progreso de lealtad.
- **Manejo de errores con marca:** páginas personalizadas para `403`, `404`, `405` y `500`, y notificaciones unificadas con `_flash.html`.

## Capturas de pantalla

### Landing pública y galería de flashes
<img src="./home.png" alt="Landing pública de InkFlow" width="850">

### Landing pública y galería de flashes
<img src="./admin.png" alt="Landing pública de InkFlow" width="850">

### Panel de administrador
<img src="./<img width="1208" height="3108" alt="paneladmin" src="https://github.com/user-attachments/assets/0c6dc044-0371-43f5-977e-0a17ac3dd8ea" />
" alt="Panel de administrador de InkFlow" width="850">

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

El panel está protegido: `/admin` redirige a `/login` si no hay sesión activa. **No se comparten credenciales de administrador**; el acceso de demostración es bajo solicitud.

## Stack tecnológico

- **Backend:** Python, Flask, Flask-SQLAlchemy, Flask-Migrate, Flask-WTF (CSRF), Gunicorn
- **Base de datos:** PostgreSQL (producción) / SQLite (desarrollo y pruebas)
- **Frontend:** HTML5, CSS3, JavaScript, Jinja2, Chart.js 4.4.1
- **Integraciones:** Wompi (Checkout + Webhooks), Cloudinary, Telegram Bot API (`requests`), WhatsApp
- **Testing & CI:** Pytest, Ruff, GitHub Actions, Docker Compose
- **Despliegue:** Render

## Mi rol en el proyecto

Proyecto personal desarrollado por **Cristian David Montenegro Rojas** (**Desarrollo full stack con apoyo de IA**). Definí los requisitos, armé la arquitectura con Flask, integré Wompi, Cloudinary y Telegram, configuré el despliegue en Render y probé los flujos de reserva y pago. Para la implementación y documentación me apoyé en herramientas de IA, revisando y ajustando el código.

## Seguridad implementada

- **Protección CSRF (`Flask-WTF`):** activa en todos los formularios `POST` (`WTF_CSRF_ENABLED = False` únicamente en `TestingConfig`), con `@csrf.exempt` exclusivo para `/webhook/wompi` (autenticado por firma SHA-256).
- **Rutas mutables solo por `POST`:** `/completar/<id>`, `/pagar_deposito/<id>`, `/borrar/<id>` y `/borrar_flash/<id>` rechazan peticiones `GET` (`405`).
- **Variables de entorno estrictas:** en producción (`FLASK_ENV=production`) es obligatorio definir `SECRET_KEY` y `DATABASE_URL`; ninguna credencial vive en el código.
- **Cabeceras y sesiones seguras:** `HttpOnly`, `SameSite=Lax`, `Secure` en producción, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY` y `Referrer-Policy`.

## Cómo ejecutar este proyecto localmente

1. **Clona el repositorio:**
   ```bash
   git clone https://github.com/cristianmontenegro-dev/inkflow.git
   cd inkflow
