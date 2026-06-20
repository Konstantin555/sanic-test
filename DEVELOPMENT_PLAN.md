# Детальный план разработки (по фазам)

> Пошаговый рабочий план реализации тестового задания. Опирается на [PLAN.md](PLAN.md)
> (архитектура, модель данных, эндпоинты) и фиксирует **конкретные действия, файлы и проверки** по каждой фазе.
>
> Стек (последние стабильные на 2026-06-20): **Python 3.14 · uv · Sanic 25.12 · sanic-ext · SQLAlchemy 2.0 (async) · asyncpg · Alembic · Pydantic v2 · PostgreSQL 18 · Docker Compose**.
> Решения: **JWT** (access-токен) · **sanic-ext** (валидация/DI/OpenAPI) · **argon2** (argon2-cffi).

## Как пользоваться планом

- Каждая фаза = логический инкремент, который завершается **рабочим коммитом** и проходит свой **«Criterion готовности фазы»** (DoD).
- Внутри фазы задачи идут в порядке выполнения; чекбоксы `[ ]` отмечаем по мере готовности.
- Принцип «вертикальных срезов»: к концу фазы 1 уже поднимается `docker compose up` с health-роутом — дальше только наращиваем функциональность.
- Коммитим часто, маленькими осмысленными коммитами (Conventional Commits: `feat:`, `chore:`, `test:`, `docs:`, `fix:`).
- **Комментарии и докстринги пишем сразу вместе с кодом**, а не в конце (см. раздел 9 в [PLAN.md](PLAN.md)).

---

## Фаза 1 — Каркас проекта и инфраструктура

**Цель:** репозиторий поднимается через `docker compose up`, приложение отвечает на health-check, есть подключение к БД и базовая документация.

### 1.1 Инициализация репозитория и uv
- [ ] `git init`, создать репозиторий на GitHub (публичный).
- [ ] `uv init` → создать `pyproject.toml` (имя проекта, `requires-python = ">=3.14"`).
- [ ] Добавить рантайм-зависимости: `uv add sanic sanic-ext sqlalchemy[asyncio] asyncpg alembic pydantic pydantic-settings pyjwt argon2-cffi`.
- [ ] Добавить dev-зависимости: `uv add --dev ruff mypy pytest pytest-asyncio sanic-testing httpx`.
- [ ] Зафиксировать `uv.lock` (коммитим).
- [ ] `.gitignore` (`.venv/`, `__pycache__/`, `.env`, `*.pyc`, `.pytest_cache/`, `.ruff_cache/`, `.mypy_cache/`).
- [ ] `.dockerignore` (`.venv`, `.git`, `__pycache__`, `tests` опционально, `*.md` оставить).

### 1.2 Скелет директорий
- [ ] Создать структуру из раздела 1 [PLAN.md](PLAN.md): `app/` (db, models, schemas, repositories, services, api, security, middleware, utils), `migrations/`, `tests/`.
- [ ] Везде `__init__.py` с кратким module-docstring.

### 1.3 Конфигурация
- [ ] `app/config.py`: `Settings(BaseSettings)` на `pydantic-settings` — читает ENV: `APP_HOST/PORT`, `DATABASE_URL`, `JWT_SECRET/ALGORITHM/EXPIRE_MINUTES`, `WEBHOOK_SECRET_KEY`, дефолтные `DEFAULT_USER_*` / `DEFAULT_ADMIN_*`.
- [ ] `get_settings()` с кешированием (`@lru_cache`).
- [ ] `.env.example` — шаблон всех переменных без секретов (с `WEBHOOK_SECRET_KEY=gfdmhghif38yrf9ew0jkf32` как в примере ТЗ).

### 1.4 Подключение к БД
- [ ] `app/db/base.py`: `class Base(DeclarativeBase)`.
- [ ] `app/db/engine.py`: `create_async_engine(DATABASE_URL)`, `async_sessionmaker(expire_on_commit=False)`.

### 1.5 App factory + lifecycle + sanic-ext
- [ ] `app/server.py`: `create_app() -> Sanic`.
  - регистрация sanic-ext (`Extend(app)`), конфиг OpenAPI (title/version).
  - `@app.before_server_start` — создать engine/sessionmaker в `app.ctx`.
  - `@app.after_server_stop` — `await engine.dispose()`.
  - middleware: открыть `AsyncSession` в `request.ctx`, закрыть в `on_response`.
  - health-роут `GET /health` → `{"status": "ok"}` (с реальным `SELECT 1` к БД).
  - регистрация blueprint-группы из `app/api/__init__.py` (пока пустой/health).
- [ ] `app/utils/errors.py`: базовые exception-handlers → единый JSON-формат ошибок.

### 1.6 Docker
- [ ] `Dockerfile`: multi-stage, база `python:3.14-slim`, установка uv, `uv sync --frozen --no-dev`, non-root user, `entrypoint.sh`.
- [ ] `entrypoint.sh`: `uv run alembic upgrade head` → `uv run sanic app.server:create_app --factory --host 0.0.0.0 --port 8000`.
- [ ] `docker-compose.yml`: сервис `db` (`postgres:18`, volume, healthcheck `pg_isready`), сервис `app` (`depends_on: db service_healthy`, env_file `.env`, ports `8000:8000`).

### 1.7 Документация (черновики)
- [ ] `CLAUDE.md` — по разделу 10 [PLAN.md](PLAN.md) (назначение, структура, команды uv/ruff/mypy/pytest/alembic, best practices Sanic+Python, правила БД, стиль докстрингов, DoD).
- [ ] `README.md` — черновик (название, стек, заглушки разделов запуска).

### ✅ Criterion готовности фазы 1
- `docker compose up --build` поднимает БД и приложение без ошибок.
- `curl localhost:8000/health` → `{"status":"ok"}` и реально достукивается до Postgres.
- `ruff check` и `mypy app` проходят на пустом каркасе.
- Запушено в GitHub.

---

## Фаза 2 — Модели, миграции, репозитории

**Цель:** схема БД создаётся миграцией, seed-миграция заводит тестовых пользователя+счёт и админа, есть слой доступа к данным.

### 2.1 ORM-модели
- [ ] `app/models/user.py`: `User` (id, email UNIQUE, full_name, hashed_password, is_admin bool default false, created_at/updated_at). Связь `accounts` (1-N).
- [ ] `app/models/account.py`: `Account` (id, user_id FK ON DELETE CASCADE, balance `Numeric(18,2)` default 0, created_at/updated_at). Связь `payments`.
- [ ] `app/models/payment.py`: `Payment` (id, transaction_id `String`/`UUID` **UNIQUE NOT NULL**, account_id FK, user_id FK, amount `Numeric(18,2)`, created_at).
- [ ] Общий миксин `TimestampMixin` (created_at/updated_at) в `app/models/`.
- [ ] Использовать `Mapped[...]` / `mapped_column(...)` (стиль SQLAlchemy 2.0).

### 2.2 Alembic
- [ ] `alembic init migrations`, настроить `migrations/env.py` под async-engine и `target_metadata = Base.metadata`, `DATABASE_URL` из настроек.
- [ ] `alembic.ini` — без хардкода URL (берём из ENV).
- [ ] `uv run alembic revision --autogenerate -m "initial schema"` → проверить руками индексы/уникальные ключи (email, transaction_id), типы Numeric. Файл: `0001_initial_schema`.

### 2.3 Seed-миграция (данные для тестирования из ТЗ)
- [ ] `0002_seed_data`: вставить
  - тестового **пользователя** + его **счёт** (с начальным балансом),
  - тестового **администратора**.
- [ ] Пароли хешировать argon2 прямо в миграции (импорт функции из `app/security/password.py`), значения логин/пароль брать из ENV (`DEFAULT_*`), чтобы попали в README.
- [ ] В `downgrade` — удалить вставленные записи.

### 2.4 Репозитории
- [ ] `app/repositories/user_repo.py`: get_by_id, get_by_email, list, create, update, delete.
- [ ] `app/repositories/account_repo.py`: get_by_id, list_by_user, get_by_user_and_id, create, increment_balance (атомарно).
- [ ] `app/repositories/payment_repo.py`: get_by_transaction_id, create, list_by_user.
- [ ] Все методы — async, принимают `AsyncSession`, типизированы, с докстрингами.

### ✅ Criterion готовности фазы 2
- `uv run alembic upgrade head` на чистой БД создаёт все таблицы + сидовые данные.
- `alembic downgrade base` откатывается без ошибок.
- В БД видны тестовые пользователь, его счёт и админ (проверка через psql/health).
- Репозитории покрыты type-hints, `mypy` проходит.

---

## Фаза 3 — Аутентификация и роуты пользователя/админа

**Цель:** работает login по email/password (JWT), доступны роуты пользователя и админ-CRUD с ролевым доступом.

### 3.1 Безопасность
- [ ] `app/security/password.py`: `hash_password` / `verify_password` (argon2-cffi), с докстрингами.
- [ ] `app/security/jwt.py`: `create_access_token(user)` (payload: `sub`=user_id, `is_admin`, `exp`), `decode_token`. Алгоритм/секрет из конфигурации.

### 3.2 Middleware и декораторы доступа
- [ ] `app/middleware/auth.py`:
  - извлечь Bearer-токен, декодировать, подгрузить пользователя в `request.ctx.user`.
  - декоратор `@protected` (401, если нет/невалиден токен).
  - декоратор `@admin_required` (403, если `is_admin` ложно).

### 3.3 Pydantic-схемы
- [ ] `schemas/auth.py`: `LoginIn`, `TokenOut`.
- [ ] `schemas/user.py`: `UserOut` (id, email, full_name), `UserCreateIn`, `UserUpdateIn`.
- [ ] `schemas/account.py`: `AccountOut` (id, balance), `PaymentOut`.

### 3.4 Сервисы
- [ ] `services/auth_service.py`: `authenticate(email, password) -> token`.
- [ ] `services/user_service.py`: CRUD-логика + сборка «пользователь со счетами».
- [ ] `services/account_service.py`: списки счетов/платежей пользователя.

### 3.5 Роуты (blueprints, валидация через sanic-ext `@validate`)
- [ ] `api/auth.py`: `POST /auth/login`.
- [ ] `api/users.py`:
  - `GET /users/me` (`@protected`) → id, email, full_name.
  - `GET /users/me/accounts` (`@protected`) → счета с балансами.
  - `GET /users/me/payments` (`@protected`) → платежи.
- [ ] `api/users.py` (admin, `@admin_required`):
  - `POST /admin/users`, `PATCH /admin/users/{id}`, `DELETE /admin/users/{id}`,
  - `GET /admin/users`, `GET /admin/users/{id}/accounts`.
- [ ] `GET /admin/me` (или общий `/users/me`) для админа.
- [ ] Зарегистрировать blueprints в `api/__init__.py`.

### ✅ Criterion готовности фазы 3
- Login тестового пользователя и админа возвращает валидный JWT.
- `/users/me` возвращает свои данные; обычный юзер получает 403 на admin-роутах.
- Админ создаёт/обновляет/удаляет пользователя и видит список со счетами.
- Эндпоинты видны в Swagger UI (sanic-ext).

---

## Фаза 4 — Подпись и вебхук (ядро ТЗ)

**Цель:** корректная обработка вебхука платёжной системы с проверкой подписи, идемпотентностью и атомарным начислением.

### 4.1 Подпись
- [ ] `app/security/signature.py`:
  - `build_signature_payload(...)` — конкатенация значений в **алфавитном порядке ключей**: `{account_id}{amount}{transaction_id}{user_id}{secret_key}`.
  - `make_signature(...)` → `sha256(...).hexdigest()`.
  - `verify_signature(...)` → сравнение через `hmac.compare_digest` (timing-safe).
  - **Подробные комментарии** про порядок ключей и формат `amount` (зафиксировать, как сериализуем число — критично для совпадения хеша; по примеру ТЗ `100` → `"100"`).

### 4.2 Схема вебхука
- [ ] `schemas/webhook.py`: `WebhookIn` (transaction_id, user_id:int, account_id:int, amount:Decimal, signature:str) + `WebhookResult`.

### 4.3 Сервис платежей (бизнес-ядро)
- [ ] `services/payment_service.py: process_webhook(session, data)`:
  1. проверить подпись → иначе `400/401`.
  2. **идемпотентность**: если `Payment` с таким `transaction_id` уже есть → вернуть «already processed» без начисления.
  3. найти счёт `account_id` у `user_id`; если нет — **создать** с нулевым балансом.
  4. в одной транзакции: вставить `Payment` + атомарно `balance += amount` (`with_for_update` или `UPDATE ... balance = balance + :amount`).
  5. обработать гонку: `IntegrityError` на уникальном `transaction_id` → откат + «already processed».
- [ ] Все шаги снабдить комментариями со ссылкой на требования ТЗ.

### 4.4 Роут вебхука
- [ ] `api/webhook.py`: `POST /webhook/payment` (public, защита по подписи), валидация `WebhookIn`, вызов сервиса, осмысленные коды ответов.

### ✅ Criterion готовности фазы 4
- Валидный вебхук (подпись из примера ТЗ) → счёт пополнен на `amount`.
- Невалидная подпись → ошибка, начисления нет.
- Повторный вебхук с тем же `transaction_id` → баланс не меняется.
- Если счёта не было — он создаётся автоматически.
- Проверено вручную через `curl`/Swagger с заранее посчитанной подписью.

---

## Фаза 5 — Тесты, качество, документация, публикация

**Цель:** проект покрыт тестами, проходит линтеры, документация полная, разворачивается с нуля и опубликован.

### 5.1 Тесты
- [ ] `tests/conftest.py`: фикстуры тестовой БД (отдельная схема/контейнер), `sanic-testing` клиент, авторизованные клиенты (user/admin), откат транзакций между тестами.
- [ ] `tests/test_signature.py`: генерация/проверка подписи (в т.ч. кейс из ТЗ → ожидаемый хеш `7b47...8bc8`).
- [ ] `tests/test_webhook.py`: валидная/невалидная подпись; **идемпотентность** (двойной вызов = одно начисление); автосоздание счёта.
- [ ] `tests/test_auth.py`: login успех/провал, доступ к `/users/me`.
- [ ] `tests/test_users_admin.py`: ролевой доступ (403 для юзера), admin CRUD.
- [ ] `tests/test_accounts.py`: списки счетов и платежей пользователя.

### 5.2 Качество кода
- [ ] Пройтись по всему коду: docstrings у модулей/функций/классов, inline-комментарии в нетривиальных местах (подпись, идемпотентность, транзакции).
- [ ] `uv run ruff check --fix` и `uv run ruff format`.
- [ ] `uv run mypy app` — без ошибок типов.
- [ ] `uv run pytest` — все тесты зелёные.

### 5.3 Документация
- [ ] Финализировать `README.md`:
  - описание проекта и эндпоинтов (ссылка на Swagger `/docs`).
  - **Запуск через Docker**: `cp .env.example .env` → `docker compose up --build` (миграции+seed автоматически).
  - **Запуск без Docker**: Postgres 18 + `uv sync` + ENV + `uv run alembic upgrade head` + `uv run sanic ... --factory`.
  - **Дефолтные учётки** пользователя и админа (email/password из seed).
  - примеры `curl` для login и вебхука (с готовой подписью).
- [ ] Проверить, что `CLAUDE.md` соответствует финальному коду.

### 5.4 Финальная проверка и публикация
- [ ] **Чистый прогон**: `docker compose down -v` → `docker compose up --build` на пустых volume → пройти весь сценарий (login → вебхук → балансы).
- [ ] Прогнать тесты внутри контейнера/локально.
- [ ] (Опционально) GitHub Actions: lint + mypy + tests на push.
- [ ] Финальный коммит, тег, пуш в публичный репозиторий; проверить README на странице GitHub.

### ✅ Criterion готовности фазы 5 (= сдача задания)
- `docker compose up` с нуля разворачивает рабочее приложение.
- Все требования ТЗ выполнены и покрыты тестами (особенно подпись + идемпотентность).
- `ruff`/`mypy`/`pytest` зелёные.
- README с инструкциями (Docker и без) и дефолтными учётками; код прокомментирован.
- Репозиторий публичен на GitHub.

---

## Сквозной чек-лист соответствия ТЗ (финальная сверка)

- [ ] Сущности: User, Admin (роль), Account (баланс, привязан к юзеру), Payment (uniq id + сумма).
- [ ] Пользователь: login, /me, список счетов с балансами, список платежей.
- [ ] Админ: login, /me, create/delete/update пользователя, список пользователей + их счета.
- [ ] Вебхук: поля `transaction_id/account_id/user_id/amount/signature`.
- [ ] Подпись: SHA256 по `{account_id}{amount}{transaction_id}{user_id}{secret_key}`, secret из конфига.
- [ ] Вебхук: проверка подписи → счёт (создать если нет) → сохранить транзакцию → начислить.
- [ ] Идемпотентность: одно начисление на `transaction_id`.
- [ ] Миграция: тестовый пользователь + счёт + админ.
- [ ] Docker Compose: сервисы postgres + app.
- [ ] README: запуск с Docker и без, дефолтные email/password.
- [ ] Детальные комментарии в коде + `CLAUDE.md`.
- [ ] Публичный репозиторий GitHub.

## Буфер и риски

- Если фаза «съезжает» — приоритет ядру ТЗ (фаза 4) и DoD-критериям; «возможные улучшения» (refresh-токены, rate limiting, pagination, CI) переносим в конец README как нереализованные идеи.
- Главный технический риск — **формат сериализации `amount`** в строке подписи: зафиксировать в коде и тестом на примере из ТЗ в первую очередь (фаза 4.1).
