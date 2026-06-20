# Sanic Payments API

Асинхронное REST API для работы с пользователями, счетами и платежами.
Тестовое задание (Backend, Python).

> ⚠️ **Статус: фаза 1 (каркас).** Реализованы инфраструктура, конфигурация,
> подключение к БД, фабрика приложения и health-check. Сущности, авторизация и
> вебхук добавляются на следующих фазах — см. [DEVELOPMENT_PLAN.md](DEVELOPMENT_PLAN.md).

## Стек

Python 3.14 · uv · Sanic 25.12 · sanic-ext · SQLAlchemy 2.0 (async) · asyncpg ·
Alembic · Pydantic v2 · PostgreSQL 18 · Docker Compose.

## Запуск через Docker Compose

```bash
cp .env.example .env
docker compose up --build
```

Поднимутся два сервиса: `db` (PostgreSQL 18) и `app` (Sanic на порту 8000).
Миграции применяются автоматически при старте (появятся на фазе 2).

Проверка:

```bash
curl http://localhost:8000/health
# {"status":"ok"}
```

## Запуск без Docker

Требуется установленный PostgreSQL 18 и [uv](https://docs.astral.sh/uv/).

```bash
# 1. Зависимости и виртуальное окружение
uv sync

# 2. Конфигурация (отредактируйте DATABASE_URL под локальный Postgres)
cp .env.example .env

# 3. Миграции (после фазы 2)
uv run alembic upgrade head

# 4. Запуск приложения
uv run sanic app.server:create_app --factory --host 0.0.0.0 --port 8000
```

## Учётные данные по умолчанию

Создаются seed-миграцией (фаза 2). Значения берутся из `.env`
(`DEFAULT_USER_*` / `DEFAULT_ADMIN_*`):

| Роль | Email | Пароль |
|------|-------|--------|
| Пользователь | `user@example.com` | `user_password` |
| Администратор | `admin@example.com` | `admin_password` |

## Разработка

См. [CLAUDE.md](CLAUDE.md) — соглашения, команды (ruff/mypy/pytest), best
practices Sanic и Python.

## Документация

- [PLAN.md](PLAN.md) — архитектура, модель данных, эндпоинты.
- [DEVELOPMENT_PLAN.md](DEVELOPMENT_PLAN.md) — пошаговый план по фазам.
- [SANIC_FOR_DJANGO.md](SANIC_FOR_DJANGO.md) — отличия Sanic от Django.
