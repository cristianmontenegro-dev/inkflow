# 🎯 Guía de Defensa Técnica en Entrevista — InkFlow

Respuestas cortas en primera persona (3–5 líneas), basadas **únicamente** en lo que hoy existe y está probado en este repositorio.

---

### 1. ¿Por qué usaste Application Factory (`create_app`) y Blueprints en Flask en vez de un solo archivo?
Lo hice para desacoplar responsabilidades y poder instanciar la aplicación de forma aislada en pruebas (`create_app("testing")`) y producción (`create_app("production")`). Cada dominio vive en su propio Blueprint: `publico`, `auth`, `panel`, `webhooks`, `billing` y `superadmin`. Así evito importaciones circulares con `extensions.py` (`db`, `migrate`, `csrf`) y puedo escalar o proteger módulos por separado sin tocar toda la app.

### 2. ¿Cómo aseguraste que los enlaces de pago de Wompi no puedan ser alterados por el cliente?
En `services/pagos.py` calculo la firma de integridad en el servidor con SHA-256 usando exactamente el formato `f"{referencia}{monto_centavos}{moneda}{integrity_secret}"` (en COP y centavos) y la adjunto en `&signature:integrity=`. Así, si alguien cambia el monto en la URL del navegador, Wompi rechaza la transacción porque la firma no coincide. Además, nunca confío en la redirección del navegador para dar una cita por pagada: el estado solo cambia desde el webhook validado.

### 3. ¿Cómo validas la autenticidad de los webhooks de Wompi y por qué usas `hmac.compare_digest`?
En `blueprints/webhooks.py`, `/webhook/wompi` reconstruye el checksum SHA-256 concatenando los valores de `signature.properties` (resueltos desde `data`, serializando booleanos como `"true"`/`"false"`), el `timestamp` y `WOMPI_EVENT_SECRET`. Luego lo comparo contra `signature.checksum` o `X-Event-Checksum` usando `hmac.compare_digest`, que hace una comparación en tiempo constante para reducir el riesgo de ataques de temporización (*timing attacks*). También valido tipos y payloads malformados devolviendo `400` y, si la firma falla o falta en producción, devuelvo `401`.

### 4. ¿Qué es la idempotencia y cómo la garantizaste en `/webhook/wompi`?
Las pasarelas pueden reenviar el mismo webhook varias veces si hay un timeout o un reintento de red. En mi webhook manejo tres prefijos con enteros positivos (`total_reserva_ID`, `saldo_reserva_ID`, `reserva_ID`): antes de actualizar o hacer `db.session.commit()`, verifico si las banderas (`pagado` y/o `saldo_pagado`) ya están en `True`. Si ya fueron aplicadas, respondo `200 {"status": "success", "duplicate": true}` sin reescribir la base de datos ni repetir efectos secundarios.

### 5. ¿Qué medidas de seguridad web implementaste en formularios, sesiones y rutas?
Activé `Flask-WTF` (`CSRFProtect`) de forma global en todos los formularios `POST` (`WTF_CSRF_ENABLED = False` solo en `TestingConfig`), dejando `@csrf.exempt` únicamente en `/webhook/wompi` porque se autentica por firma criptográfica. Las rutas que modifican o borran datos (`/completar`, `/pagar_deposito`, `/borrar`, `/borrar_flash`) aceptan solo `POST` y devuelven aviso ante `GET`. En `/login` comparo credenciales con `secrets.compare_digest`, llamo `session.clear()` al autenticar (mitiga fijación de sesión) y bloqueo temporalmente tras 5 intentos fallidos (igual que en `/mi-perfil`, donde pido correo + WhatsApp y enmascaro el teléfono).

### 6. ¿Qué validación aplicaste a enlaces y datos que ingresa el usuario?
En `blueprints/publico.py` y `blueprints/panel.py` valido formato de correo, fecha (`AAAA-MM-DD`), hora (`HH:MM`), montos no negativos, depósito no mayor al total, bloqueo de fechas pasadas y horarios duplicados en estado pendiente. Para el campo `link_pago` creé `_normalizar_url_pago()`, que exige esquema `http` o `https` con `urlparse` y rechaza valores peligrosos como `javascript:alert(1)`. Además, en `templates/admin.html` evito renderizar enlaces de WhatsApp vacíos cuando falta método de pago o `WOMPI_PUBLIC_KEY`.

### 7. ¿Por qué usas SQLAlchemy con Flask-Migrate (Alembic) y cómo conviven SQLite y PostgreSQL?
SQLAlchemy me da consultas parametrizadas por defecto (protección contra inyección SQL) y desacopla el código del motor de base de datos, mientras Alembic versiona cada cambio de esquema (`4d3746d69924` inicial y `742a63436cc1` para `saldo_pagado`). En desarrollo y pruebas uso SQLite para clonar y ejecutar `pytest` sin dependencias externas; en producción (`FLASK_ENV=production`) exijo `DATABASE_URL` con PostgreSQL porque en el plan gratuito de Render el disco local es efímero y un archivo SQLite se perdería en reinicios o deploys. También tengo `scripts/migrar_sqlite_a_db.py` y `backup_db.py`/`restore_db.py` para respaldos JSON o `pg_dump`.

### 8. ¿Qué pruebas automatizadas tienes en `pytest` y cómo las ejecutas?
En `tests/test_app.py` tengo 16 pruebas sobre una base SQLite temporal aislada por fixture (`tmp_path` + `monkeypatch`). Cubren páginas públicas, `/health`, errores `403`/`404`, guardas de producción (`SECRET_KEY`), flujo de `/login` y bloqueo tras 5 intentos, validaciones de `/reservar`, alertas de Telegram con `patch`, rutas `POST`-only, doble verificación en `/mi-perfil`, persistencia entre reinicios, migración y backup/restore, firma y URL de Wompi, checksum + `caplog` sin fuga de secretos, idempotencia del webhook, CSRF activo y exportación de `saldo_pagado`. Se corren con `python -m pytest -v`.

### 9. ¿Cómo funciona tu flujo de CI, contenedores y despliegue en Render?
En `.github/workflows/ci.yml`, cada push o PR corre sobre Python 3.11: instala `requirements.txt`, ejecuta `ruff check` (`E9,F63,F7,F82`) y corre `pytest -v`. Para entorno local reproducible tengo `Dockerfile` (`python:3.11-slim`) y `docker-compose.yml` con PostgreSQL 16. En Render uso `Procfile` (`web: gunicorn App:app`), aplico migraciones con `python -m flask --app App db upgrade`, defino variables obligatorias en entorno y monitoreo disponibilidad con el endpoint `GET /health` (que ejecuta `SELECT 1` contra la base de datos).

### 10. ¿Cómo usaste inteligencia artificial en este proyecto sin perder criterio técnico?
Usé IA como apoyo para acelerar la refactorización a Blueprints, escribir pruebas base y revisar el código, pero validé cada cambio ejecutando tests, linters y leyendo los archivos línea por línea. El mejor ejemplo fue la auditoría de seguridad: detecté y eliminé un log `"DEBUG Wompi"` en `blueprints/webhooks.py` que imprimía `secret[:12]` y `concatenado[:120]`, y lo cubrí con un test (`caplog`) que falla si cualquier secreto o prefijo llega a los logs. También encontré y corregí `models/__init__.py` (importación truncada con `SyntaxError`) y `services/__init__.py` (archivo sobrescrito por error), además de ajustar el README para no prometer funciones SaaS que aún no están construidas.
