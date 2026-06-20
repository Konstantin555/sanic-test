# CLAUDE.md

Руководство по работе с этим репозиторием для разработчиков и AI-ассистентов.
Цель — чтобы любой код в проекте писался **по лучшим практикам Sanic и Python**
и был единообразным.

## Назначение проекта

Асинхронное REST API (тестовое задание) для работы с пользователями, счетами и
платежами. Поддерживает авторизацию пользователя/администратора, просмотр своих
счетов/платежей, админ-CRUD пользователей и обработку вебхука платёжной системы
с проверкой подписи и идемпотентным начислением.

Подробности: [PLAN.md](PLAN.md) (архитектура, модель данных, эндпоинты),
[DEVELOPMENT_PLAN.md](DEVELOPMENT_PLAN.md) (пошаговый план по фазам).

## Стек

Python 3.14 · uv · Sanic 25.12 · sanic-ext · SQLAlchemy 2.0 (async) · asyncpg ·
Alembic · Pydantic v2 · PostgreSQL 18 · Docker Compose.
Аутентификация — JWT. Хеширование паролей — argon2 (argon2-cffi).

## Структура репозитория

```
app/
├── server.py        # фабрика приложения create_app() — точка сборки
├── config.py        # настройки (pydantic-settings, читает ENV)
├── db/              # base (DeclarativeBase) + engine/sessionmaker (async)
├── models/          # ORM-модели SQLAlchemy (фаза 2)
├── schemas/         # Pydantic-схемы валидации/сериализации
├── repositories/    # доступ к данным (запросы к БД)
├── services/        # бизнес-логика
├── api/             # роуты (Blueprints) + register_blueprints()
├── security/        # пароли (argon2), JWT, подпись вебхука (SHA256)
├── middleware/      # аутентификация, проверка роли
└── utils/           # единый формат ошибок
migrations/          # Alembic (схема + seed-данные) — фаза 2
tests/               # pytest + sanic-testing — фаза 5
```

## Команды

Все команды запускаются через uv (создаёт/использует `.venv` из `uv.lock`).

| Действие | Команда |
|----------|---------|
| Установить зависимости | `uv sync` |
| Запустить приложение | `uv run sanic app.server:create_app --factory --host 0.0.0.0 --port 8000` |
| Запустить через Docker | `docker compose up --build` |
| Линтер | `uv run ruff check` |
| Форматирование | `uv run ruff format` |
| Типы | `uv run mypy app` |
| Тесты | `uv run pytest` |
| Новая миграция | `uv run alembic revision --autogenerate -m "..."` |
| Применить миграции | `uv run alembic upgrade head` |
| Добавить зависимость | `uv add <pkg>` / dev: `uv add --dev <pkg>` |

## Соглашения и best practices

### Python
- PEP8; форматирование и линт — **ruff** (line-length 100). Перед коммитом:
  `uv run ruff format && uv run ruff check --fix`.
- **Type hints обязательны** везде; `uv run mypy app` должен проходить (strict).
- Деньги — только `Decimal` / `Numeric`, **никогда не `float`**.
- Секреты — только через ENV (`app/config.py`), не в коде и не в git.
- Импорты — абсолютные (`from app.db.engine import ...`).

### Sanic
- Приложение собирается через **app factory** `create_app()` — никаких
  глобальных `Sanic()` на уровне модуля.
- Роуты группируются в **Blueprints** и регистрируются в
  `app/api/__init__.py:register_blueprints`. Хендлеры — тонкие: вся
  бизнес-логика в `services/`, доступ к данным — в `repositories/`.
- Ресурсы (engine, пул соединений) создаются в `before_server_start` и
  освобождаются в `after_server_stop`; хранятся в `app.ctx`.
- Данные на время запроса (сессия БД, текущий пользователь) — в `request.ctx`.
- Валидация входа — Pydantic-схемы (через sanic-ext `@validate`); ошибки — в
  едином JSON-формате через `app/utils/errors.py`.
- Никаких **блокирующих** вызовов в async-хендлерах (sync-драйверы,
  `requests`, `time.sleep`, тяжёлый CPU) — только async-аналоги.

### База данных
- SQLAlchemy 2.0 в async-режиме (`asyncpg`); модели в стиле
  `Mapped[...]` / `mapped_column(...)`.
- Паттерн **«сессия на запрос»**: сессия в `request.ctx.session`, открывается в
  middleware и гарантированно закрывается после ответа.
- Коммит/rollback бизнес-операций — **явно в сервисах** (не в middleware).
- Доступ к данным — через репозитории, не «сырыми» запросами из хендлеров.
- Миграции — только через Alembic; схема — источник истины в `app/models`.

### Комментарии и документация (обязательно)
- Module-docstring в начале каждого модуля — за что он отвечает.
- Docstring у каждой функции/метода/класса: назначение, параметры, возвращаемое
  значение, бросаемые исключения.
- Inline-комментарии в нетривиальных местах (подпись вебхука, идемпотентность,
  транзакции) объясняют **«почему»**, а не пересказывают код.
- Бизнес-правила из ТЗ помечать пояснением со ссылкой на требование.

## Git / коммиты
- **Не добавлять** в сообщения коммитов trailer `Co-Authored-By` (в т.ч. для
  AI-ассистентов) и любые упоминания авторства ассистента. Автор коммита —
  только владелец репозитория.
- Сообщения коммитов — в стиле Conventional Commits (`feat:`, `fix:`, `chore:`,
  `docs:`, `test:`).

## Definition of Done (для задачи/PR)
- Код прокомментирован (docstrings + пояснения в сложных местах).
- `ruff check`, `ruff format`, `mypy app`, `pytest` — зелёные.
- Новый функционал покрыт тестами.
- `docker compose up` с нуля поднимает рабочее приложение.
- README/доки обновлены, если менялось поведение или запуск.
