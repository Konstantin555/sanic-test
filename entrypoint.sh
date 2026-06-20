#!/usr/bin/env bash
# Точка входа контейнера приложения.
#  1) применяет миграции БД (если Alembic уже настроен — появится на фазе 2);
#  2) запускает Sanic в factory-режиме.
set -euo pipefail

# Применяем миграции только если Alembic сконфигурирован. На фазе 1 файла
# alembic.ini ещё нет — шаг пропускается, и приложение всё равно стартует.
if [ -f "alembic.ini" ]; then
    echo "[entrypoint] Applying database migrations..."
    uv run --frozen --no-dev alembic upgrade head
else
    echo "[entrypoint] alembic.ini not found — skipping migrations (phase 1)."
fi

echo "[entrypoint] Starting Sanic server..."
exec uv run --frozen --no-dev sanic app.server:create_app \
    --factory \
    --host "${APP_HOST:-0.0.0.0}" \
    --port "${APP_PORT:-8000}"
