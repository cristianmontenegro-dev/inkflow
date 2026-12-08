# 🤝 Guía de Contribución a InkFlow

¡Gracias por tu interés en contribuir a **InkFlow**! Este proyecto sigue buenas prácticas de ingeniería, control de versiones, seguridad web y pruebas automatizadas.

## 🧭 Flujo de Trabajo (Git Flow Simplificado)
1. Haz un fork del repositorio y clona tu copia local.
2. Crea una rama desde `main` siguiendo la convención:
   - `feat/nombre-funcionalidad` (nuevas características)
   - `fix/descripcion-bug` (corrección de errores)
   - `refactor/descripcion` (mejoras internas sin cambiar comportamiento)
   - `security/descripcion` (parches o endurecimiento de seguridad)
3. Nunca hagas commits directo sobre `main`.

## ⚙️ Configuración Local
1. Crea un entorno virtual (`python -m venv venv`) e instala dependencias (`pip install -r requirements.txt`).
2. Copia `.env.example` a `.env` con credenciales de prueba (**nunca** subas `.env` ni archivos `*.db`).
3. Para pruebas locales aisladas usa `DATABASE_PATH=./test.db` para no alterar tus datos locales.

## 🧪 Estándares de Código y Pruebas
- Ejecuta la suite completa de pruebas antes de abrir un PR:
  ```bash
  pytest -v
  ```
- Toda nueva ruta o bug corregido debe incluir al menos un test automatizado en `tests/test_app.py`.
- Las rutas que modifican datos en BD deben usar estrictamente `POST` y consultas SQL parametrizadas.

## 💬 Convención de Commits (Conventional Commits)
Usa mensajes claros en español con prefijo estándar:
- `feat:` nueva funcionalidad
- `fix:` corrección de error
- `security:` mejora de seguridad
- `refactor:` reestructuración sin cambio funcional
- `docs:` cambios en documentación
- `test:` pruebas unitarias o de integración

## 📬 Pull Requests
- Describe **qué** cambia, **por qué** y **cómo se probó**.
- Adjunta capturas de pantalla si modificaste vistas HTML/CSS.
