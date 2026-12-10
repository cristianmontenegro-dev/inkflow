# 🛡️ Estrategia de Backups y Restauración — InkFlow

## 1. Respaldo Automático en Producción
Cuando la aplicación corre sobre **PostgreSQL** (`DATABASE_URL`):
- **Opción A (Nativa del proveedor):**
  - **Render Managed Postgres / Neon:** cuentan con snapshots/point-in-time según plan, pero **siempre** conviene mantener una copia externa propia.
- **Opción B (Respaldo automático programado con GitHub Actions o Render Cron):**
  1. Programa un cron diario (ej. 03:00 `America/Bogota`, `0 8 * * *` UTC) que ejecute:
     ```bash
     python scripts/backup_db.py --pg-dump --output backups/inkflow_$(date +%Y%m%d).sql
     ```
     *(o `python scripts/backup_db.py` para exportar copia portátil JSON).*
  2. Sube el artefacto cifrado a un bucket privado o almacenamiento externo (nunca a un repositorio público de Git).

## 2. Cómo Probar una Restauración (Simulacro Seguro)
**Nunca** pruebes una restauración directo sobre producción. Hazlo contra una base local o de staging:

```bash
# 1. Crear respaldo portátil de la BD actual
python scripts/backup_db.py --output backups/prueba.json

# 2. Restaurar sobre una base de datos de prueba aislada
set DATABASE_PATH=./backups/test_restore.db   # (en CMD)
python scripts/restore_db.py --input backups/prueba.json --confirm
```

Para restaurar un archivo SQL generado con `--pg-dump` sobre PostgreSQL:
```bash
psql "$DATABASE_URL" -f backups/inkflow_YYYYMMDD.sql
```

## 3. Migración Inicial desde una Copia de `inkflow.db`
```bash
# Copia primero tu archivo sin tocar el original
copy inkflow.db copia_inkflow.db
set DATABASE_URL=postgresql://usuario:clave@host/inkflow?sslmode=require
flask --app App db upgrade
python scripts/migrar_sqlite_a_db.py --sqlite ./copia_inkflow.db
del copia_inkflow.db
```
