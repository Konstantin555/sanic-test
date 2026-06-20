# syntax=docker/dockerfile:1
#
# Образ приложения. Базируется на python:3.14-slim, зависимости ставятся через
# uv из локфайла (воспроизводимая сборка). Запуск — от непривилегированного
# пользователя через entrypoint (миграции + старт Sanic).

FROM python:3.14-slim

# Поведение Python/uv в контейнере:
#  - не писать .pyc и не буферизовать stdout (удобнее логи);
#  - uv копирует пакеты (а не симлинкует) и компилирует байт-код для скорости.
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    PATH="/app/.venv/bin:$PATH"

# Бинарь uv из официального образа (закрепляем минорную версию).
COPY --from=ghcr.io/astral-sh/uv:0.11 /uv /bin/uv

WORKDIR /app

# Сначала ставим зависимости — слой кешируется, пока не меняются pyproject/lock.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

# Затем копируем исходный код приложения и миграции.
COPY . .

# Непривилегированный пользователь для запуска приложения.
RUN useradd --create-home --uid 1000 appuser \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

ENTRYPOINT ["./entrypoint.sh"]
