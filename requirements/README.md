# 🖋️ InkFlow — Reservas, Flashes y Cobros para Tatuadores

> **El sistema de reservas y drops para tatuadores independientes.**  
> *Del primer trazo a tu primer cliente.*

[![Live Demo](https://img.shields.io/badge/Live_Demo-Visitar_App-e63946?style=for-the-badge&logo=render)](https://inkflow-fpcn.onrender.com)
![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.0-000000?style=for-the-badge&logo=flask&logoColor=white)
![Cloudinary](https://img.shields.io/badge/Cloudinary-Media_CDN-3448C5?style=for-the-badge&logo=cloudinary&logoColor=white)

## ¿Qué es InkFlow?

InkFlow es una aplicación web diseñada para resolver el caos de gestionar citas por Instagram DMs. Permite a los tatuadores independientes mostrar su galería de diseños (flashes), gestionar reservas con fecha y hora exactas, cobrar depósitos por Nequi, Daviplata o link de pago, y administrar todo desde un panel privado y seguro.

## Características Principales

- **Galería de Flash Interactiva**: Subida de imágenes a la nube (Cloudinary) con vista ampliada *Lightbox* y botón para pre-llenar la reserva con el diseño elegido.
- **Sistema de Reservas Anti-Colisión**: Los clientes eligen día y hora exactos, reciben sugerencia automática del 30% de depósito y se bloquean horarios duplicados o fechas pasadas.
- **Métodos de Pago y Cobro por WhatsApp**: Tarjetas de pago directo para **Nequi**, **Daviplata/Llave** y **Link de Pago (Wompi/Bold/MercadoPago)**, más botón en `/admin` para enviar el cobro codificado por WhatsApp o copiarlo con 1 clic.
- **Alertas por Telegram**: Notificación instantánea al chat del tatuador cada vez que entra una reserva nueva (con nombre, WhatsApp, fecha, hora, idea y depósito).
- **Panel de Administrador**: Vista privada protegida con sesión, buscador por cliente/idea/teléfono, filtro por fecha y gestión completa de citas e historial.
- **Gráfico de Ingresos y Métricas**: Contadores en tiempo real (citas pendientes, completadas, ingresos totales, Lista VIP) y gráfico de barras con **Chart.js 4.4.1**.
- **Exportación de Datos**: Descarga de reportes financieros en **Excel (`.csv` UTF-8 BOM)** y texto plano (`.txt`).
- **Portal de Cliente (`/mi-perfil`)**: Consulta segura con correo + WhatsApp, barra de progreso del programa de lealtad y acceso rápido a pago de abono.
- **Reseñas, Lista VIP y Página 404**: Captura de reseñas verificadas, suscriptores VIP para nuevos drops, modo claro/oscuro y botón flotante de WhatsApp.

## Stack Tecnológico

- **Backend**: Python, Flask, Gunicorn
- **Base de Datos**: SQLite (`sqlite3.Row` + consultas parametrizadas)
- **Frontend**: HTML5, CSS3, JavaScript, Jinja2, Chart.js 4.4.1
- **Almacenamiento e Integraciones**: Cloudinary (imágenes), Telegram Bot API (`requests`), WhatsApp (`wa.me`)
- **Testing & CI**: Pytest, Ruff, GitHub Actions
- **Despliegue**: Render

## Seguridad Implementada

- **Rutas mutables solo por `POST`**: `/completar/<id>`, `/pagar_deposito/<id>`, `/borrar/<id>` y `/borrar_flash/<id>` rechazan peticiones `GET` (manejador `405` incluido).
- **Credenciales fuera del código**: `SECRET_KEY`, `ADMIN_USER`, `ADMIN_PASS`, Cloudinary y Telegram se leen exclusivamente desde variables de entorno.
- **Portal `/mi-perfil` protegido**: Requiere correo + WhatsApp coincidente, enmascara el teléfono (`•••• 1966`) y bloquea tras 5 intentos fallidos durante 10 minutos.
- **Cabeceras y sesiones seguras**: `HttpOnly`, `SameSite=Lax`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY` y comparación en tiempo constante (`secrets.compare_digest`).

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
     *(Si PowerShell bloquea scripts, usa CMD o ejecuta `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.)*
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
   Copia el archivo de ejemplo `.env.example` a `.env` y rellena tus valores:
   - **Windows:** `copy .env.example .env`
   - **Mac / Linux:** `cp .env.example .env`

   Para generar una `SECRET_KEY` segura ejecuta:
   ```bash
   python -c "import secrets; print(secrets.token_hex(32))"
   ```

5. **Inicia el servidor local:**
   ```bash
   python App.py
   ```

6. **Abre la aplicación en tu navegador:**
   - Landing pública: `http://localhost:5000`
   - Panel de administrador: `http://localhost:5000/login`

## Variables de Entorno

| Variable | Descripción | Obligatoria |
| :--- | :--- | :---: |
| `SECRET_KEY` | Clave secreta para firmar sesiones y cookies de Flask | Sí |
| `ADMIN_USER` | Usuario para acceder a `/login` y `/admin` | Sí |
| `ADMIN_PASS` | Contraseña del administrador | Sí |
| `CLOUDINARY_CLOUD_NAME` | Nombre de tu cuenta en Cloudinary | Sí (para subir flashes) |
| `CLOUDINARY_API_KEY` | API Key de Cloudinary | Sí (para subir flashes) |
| `CLOUDINARY_API_SECRET` | API Secret de Cloudinary | Sí (para subir flashes) |
| `TELEGRAM_TOKEN` | Token del bot obtenido con `@BotFather` | No (recomendada) |
| `TELEGRAM_CHAT_ID` | ID de tu chat personal en Telegram | No (recomendada) |
| `DATABASE_PATH` | Ruta al archivo SQLite (por defecto `./inkflow.db`) | No |
| `FLASK_ENV` | Pon `production` en servidor para activar cookies `Secure` | No |
| `FLASK_DEBUG` | `true` solo en desarrollo local; `false` en producción | No |
| `PORT` | Puerto HTTP del servidor (por defecto `5000`) | No |

## Cómo crear el bot de Telegram para alertas

1. Abre Telegram y busca a **`@BotFather`**.
2. Envía el comando `/newbot`, elige un nombre y un usuario terminado en `bot` (ej. `inkflow_alertas_bot`).
3. Copia el **HTTP API token** que te entrega `@BotFather` y guárdalo en `TELEGRAM_TOKEN`.
4. Abre el chat de tu nuevo bot y envíale un mensaje cualquiera (ej. `Hola`).
5. Abre en tu navegador `https://api.telegram.org/bot<TU_TOKEN>/getUpdates` (reemplazando `<TU_TOKEN>`).
6. Busca el campo `"chat":{"id": 123456789}` y copia ese número en `TELEGRAM_CHAT_ID`.

## Despliegue en Render

1. Conecta tu repositorio de GitHub en Render como **Web Service**.
2. Configura:
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn App:app` (ya definido en `Procfile`)
3. Agrega todas las variables de entorno obligatorias en **Environment** antes de hacer deploy.

> [!NOTE]
> **Limitación de SQLite en Render Free:** el plan gratuito de Render utiliza un sistema de archivos efímero; en cada deploy o reinicio del servicio, `inkflow.db` puede reiniciarse. Para uso real en producción se recomienda migrar a PostgreSQL gestionado.

## Pruebas Automatizadas

Ejecuta la suite de Pytest (usa bases de datos temporales aisladas):
```bash
pytest -v
```
