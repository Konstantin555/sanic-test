# План реализации тестового задания (Backend, Python / Sanic)

> Асинхронное REST API для работы с пользователями, счетами и платежами.
> Стек: **Python 3.14 · Sanic 25.12 · SQLAlchemy 2.0 (async) · Alembic · asyncpg · Pydantic v2 · PostgreSQL 18 · uv · Docker Compose**.

### Версии зависимостей (последние стабильные на 2026-06-20)

| Компонент | Версия | Примечание |
|-----------|--------|-----------|
| Python | 3.14.x | базовый образ `python:3.14-slim` |
| PostgreSQL | 18.x | образ `postgres:18`; v19 ещё beta — не берём |
| uv | 0.11.x | менеджер пакетов/окружения (вместо pip) |
| Sanic | 25.12.x | веб-фреймворк |
| sanic-ext | актуальная | валидация (Pydantic), DI, OpenAPI/Swagger |
| argon2-cffi | актуальная | хеширование паролей |
| PyJWT | актуальная | выпуск/проверка JWT |
| SQLAlchemy | 2.0.x | async-режим; v2.1 в beta — **не берём** |
| Alembic | 1.18.x | миграции |
| asyncpg | 0.31.x | async-драйвер PostgreSQL |
| Pydantic | 2.13.x | валидация/схемы |
| pydantic-settings | 2.x | конфиг из ENV |
| sanic-testing | актуальная | тесты |

> Версии в `pyproject.toml` фиксируем нижней границей (`>=`) и лочим точные через `uv.lock`, который коммитим в репозиторий для воспроизводимых сборок.

### Принятые решения (согласовано)

- **Аутентификация:** JWT (access-токен). Refresh-токен — опционально, как «возможное улучшение».
- **sanic-ext:** используем — валидация через Pydantic-декораторы, dependency injection и авто-генерация OpenAPI/Swagger UI.
- **Хеширование паролей:** argon2 (через `argon2-cffi`).

---

## 0. Цели и критерии готовности (Definition of Done)

Тестовое считается выполненным, когда:

- [ ] Реализованы все сущности и роуты из ТЗ.
- [ ] Подпись вебхука проверяется по SHA256, транзакции идемпотентны (один `transaction_id` — одно начисление).
- [ ] В миграции создаются тестовый пользователь, его счёт и администратор.
- [ ] Проект поднимается одной командой `docker compose up`.
- [ ] Есть `README.md` с инструкцией запуска **с Docker** и **без Docker**, плюс дефолтные email/password.
- [ ] **Весь код снабжён детальными комментариями** (docstrings + поясняющие inline-комментарии в нетривиальных местах — см. раздел 9).
- [ ] Создан файл **`CLAUDE.md`** с правилами/гайдлайнами по проекту (см. раздел 10).
- [ ] Написаны тесты (минимум — на проверку подписи, идемпотентность вебхука, авторизацию, ролевой доступ).
- [ ] Репозиторий опубликован на публичном GitHub.

---

## 1. Архитектура и структура проекта

Используем слоистую архитектуру (Clean-ish): роуты → сервисы (бизнес-логика) → репозитории (доступ к БД). Это упрощает тестирование и code review.

```
sanic-test/
├── docker-compose.yml
├── Dockerfile
├── .env.example
├── .dockerignore
├── pyproject.toml            # зависимости + конфиг линтеров (ruff/black/mypy)
├── alembic.ini
├── README.md
├── CLAUDE.md                 # гайдлайны проекта (см. раздел 10)
├── PLAN.md                   # этот файл
├── SANIC_FOR_DJANGO.md       # шпаргалка для джангиста
│
├── migrations/               # Alembic
│   ├── env.py
│   └── versions/
│       ├── 0001_initial_schema.py
│       └── 0002_seed_data.py        # тест. пользователь, счёт, админ
│
├── tests/
│   ├── conftest.py           # фикстуры: тестовая БД, sanic_tester, клиенты
│   ├── test_auth.py
│   ├── test_users_admin.py
│   ├── test_accounts.py
│   ├── test_webhook.py       # подпись + идемпотентность
│   └── test_signature.py     # юнит на генерацию/проверку подписи
│
└── app/
    ├── __init__.py
    ├── server.py             # фабрика приложения create_app(), регистрация
    ├── config.py             # Pydantic Settings: чтение из ENV
    │
    ├── db/
    │   ├── __init__.py
    │   ├── engine.py         # async engine + sessionmaker, listeners
    │   └── base.py           # DeclarativeBase
    │
    ├── models/               # SQLAlchemy ORM-модели
    │   ├── user.py           # User (поле is_admin или role)
    │   ├── account.py        # Account (balance, user_id)
    │   └── payment.py        # Payment (transaction_id UNIQUE, amount, account_id)
    │
    ├── schemas/              # Pydantic-схемы (валидация вход/выход)
    │   ├── auth.py
    │   ├── user.py
    │   ├── account.py
    │   └── webhook.py
    │
    ├── repositories/         # доступ к данным (CRUD, запросы)
    │   ├── user_repo.py
    │   ├── account_repo.py
    │   └── payment_repo.py
    │
    ├── services/             # бизнес-логика
    │   ├── auth_service.py   # хеш пароля, JWT, login
    │   ├── user_service.py
    │   ├── account_service.py
    │   └── payment_service.py# обработка вебхука, начисление, идемпотентность
    │
    ├── api/                  # роуты (Blueprints)
    │   ├── __init__.py       # сборка корневого Blueprint group
    │   ├── auth.py           # POST /auth/login
    │   ├── users.py          # /users/me, /users (admin CRUD)
    │   ├── accounts.py       # /users/me/accounts, /users/me/payments
    │   └── webhook.py        # POST /webhook/payment
    │
    ├── security/
    │   ├── password.py       # argon2 хеширование (argon2-cffi)
    │   ├── jwt.py            # выпуск/валидация токена
    │   └── signature.py      # SHA256-подпись вебхука
    │
    ├── middleware/
    │   └── auth.py           # извлечение пользователя из JWT, декораторы доступа
    │
    └── utils/
        └── errors.py         # единый формат ошибок, обработчики исключений
```

---

## 2. Модель данных

### User
| поле | тип | примечание |
|------|-----|-----------|
| id | int PK | |
| email | str UNIQUE NOT NULL | логин |
| full_name | str | |
| hashed_password | str | argon2, **не plaintext** |
| is_admin | bool default false | роль (или отдельная колонка `role`) |
| created_at / updated_at | timestamptz | |

### Account
| поле | тип | примечание |
|------|-----|-----------|
| id | int PK | |
| user_id | int FK → user.id ON DELETE CASCADE | |
| balance | Numeric(18,2) default 0 | **деньги — Numeric/Decimal, не float** |
| created_at / updated_at | timestamptz | |

### Payment
| поле | тип | примечание |
|------|-----|-----------|
| id | int PK | |
| transaction_id | str/UUID **UNIQUE NOT NULL** | идемпотентность на уровне БД |
| account_id | int FK → account.id | |
| user_id | int FK → user.id | (по ТЗ присутствует в вебхуке) |
| amount | Numeric(18,2) | |
| created_at | timestamptz | |

> Уникальный индекс на `transaction_id` — главный гарант того, что повторный вебхук не начислит деньги дважды (помимо проверки в коде).

---

## 3. Аутентификация и авторизация

- **Login**: `POST /auth/login` принимает `email`/`password`, проверяет хеш, возвращает **JWT** (access-токен; refresh — опционально, можно отметить как «возможное улучшение»).
- Пароли хешируются **argon2** (через `argon2-cffi`).
- JWT-токен содержит `sub` (user_id) и `is_admin`.
- **Middleware/декораторы**:
  - `@protected` — требует валидный токен, кладёт `request.ctx.user`.
  - `@admin_required` — дополнительно проверяет роль.
- Один и тот же роут `/auth/login` и `/users/me` обслуживает и пользователя, и админа (различие — по `is_admin`).

---

## 4. Эндпоинты (REST)

### Аутентификация
| Метод | Путь | Доступ | Описание |
|-------|------|--------|----------|
| POST | `/auth/login` | public | email/password → JWT |

### Пользователь
| Метод | Путь | Доступ | Описание |
|-------|------|--------|----------|
| GET | `/users/me` | user | id, email, full_name |
| GET | `/users/me/accounts` | user | список счетов с балансами |
| GET | `/users/me/payments` | user | список своих платежей |

### Администратор
| Метод | Путь | Доступ | Описание |
|-------|------|--------|----------|
| GET | `/admin/me` (или `/users/me`) | admin | данные о себе |
| POST | `/admin/users` | admin | создать пользователя |
| PATCH| `/admin/users/{id}` | admin | обновить |
| DELETE | `/admin/users/{id}` | admin | удалить |
| GET | `/admin/users` | admin | список пользователей |
| GET | `/admin/users/{id}/accounts` | admin | счета пользователя с балансами |

### Платёжный вебхук
| Метод | Путь | Доступ | Описание |
|-------|------|--------|----------|
| POST | `/webhook/payment` | public (проверка по подписи) | обработка пополнения |

---

## 5. Логика обработки вебхука (ключевая часть ТЗ)

`POST /webhook/payment` с телом:
```json
{
  "transaction_id": "5eae174f-7cd0-472c-bd36-35660f00132b",
  "user_id": 1,
  "account_id": 1,
  "amount": 100,
  "signature": "7b47e41efe564a062029da3367bde8844bea0fb049f894687cee5d57f2858bc8"
}
```

Алгоритм (в `payment_service.process_webhook`):

1. **Валидация схемы** (Pydantic) — типы и наличие полей.
2. **Проверка подписи**:
   - строка = конкатенация значений в **алфавитном порядке ключей** + `secret_key`:
     `{account_id}{amount}{transaction_id}{user_id}{secret_key}`
   - `expected = sha256(string).hexdigest()`
   - сравнение через `hmac.compare_digest` (защита от timing-атак).
   - несовпадение → `401/400`.
3. **Идемпотентность**: если `Payment` с таким `transaction_id` уже есть → возвращаем `200 OK` (already processed), **без повторного начисления**.
4. **Счёт**: ищем `account_id` у `user_id`. Если нет — **создаём** новый счёт с нулевым балансом.
5. **В одной транзакции БД**:
   - вставляем `Payment` (UNIQUE на `transaction_id` ловит гонку),
   - увеличиваем `balance` счёта на `amount` (атомарно: `UPDATE ... SET balance = balance + :amount` или `with_for_update`).
6. Обработать гонку: при `IntegrityError` на `transaction_id` — откат, ответить «already processed».

> Важный нюанс: формирование строки подписи. Значения берём как строки; для `amount` нужно зафиксировать формат (целое vs `100.00`) — это описать в комментариях и в `CLAUDE.md`, т.к. от формата зависит хеш. По примеру из ТЗ `amount=100` → конкатенируется как `100`.

---

## 6. Конфигурация

`app/config.py` — `pydantic-settings`, читает из ENV / `.env`:

```
APP_HOST, APP_PORT
DATABASE_URL=postgresql+asyncpg://user:pass@db:5432/payments
JWT_SECRET, JWT_ALGORITHM, JWT_EXPIRE_MINUTES
WEBHOOK_SECRET_KEY=gfdmhghif38yrf9ew0jkf32      # секрет для подписи
DEFAULT_USER_EMAIL/PASSWORD, DEFAULT_ADMIN_EMAIL/PASSWORD  # для seed-миграции
```

`.env.example` — шаблон без секретов, коммитим. Реальный `.env` — в `.gitignore`.

---

## 7. База данных и миграции

- **SQLAlchemy 2.0** в async-режиме (`asyncpg`), `async_sessionmaker`.
- Сессия на запрос: создаём в middleware `before`, коммитим/откатываем и закрываем в `after` (или через зависимость/контекстный менеджер).
- **Alembic**:
  - `0001_initial_schema` — таблицы users/accounts/payments + индексы (UNIQUE на email и transaction_id).
  - `0002_seed_data` — данные для тестирования:
    - тестовый **пользователь** + его **счёт**,
    - тестовый **администратор**.
    - Пароли хешируются прямо в миграции (импортируем функцию хеша или хардкодим bcrypt-хеш — лучше вычислять, чтобы пароль был известен из ENV/README).
- Миграции прогоняются автоматически на старте контейнера (entrypoint: `alembic upgrade head` → затем запуск Sanic).

---

## 8. Docker

**`docker-compose.yml`**: два сервиса.
- `db`: `postgres:18`, volume для данных, healthcheck (`pg_isready`).
- `app`: билд из `Dockerfile`, `depends_on: db (condition: service_healthy)`, прокидывает порт, читает `.env`, на старте: `alembic upgrade head && sanic app.server:create_app --host 0.0.0.0 --port 8000 --factory`.

**`Dockerfile`**: multi-stage на базе `python:3.14-slim`, установка зависимостей через **uv** (`uv sync --frozen` из `uv.lock`), непривилегированный пользователь, `CMD` через entrypoint-скрипт. Для ускорения сборки можно использовать официальный образ `ghcr.io/astral-sh/uv` или ставить uv в build-стадии.

---

## 9. Требования к комментариям в коде ⚠️ (обязательно)

Код должен быть **детально прокомментирован** — это явное требование плана:

- **Module docstring** в начале каждого файла — за что отвечает модуль.
- **Docstring у каждой функции/метода/класса**: назначение, параметры, что возвращает, какие исключения бросает (стиль — Google или reStructuredText, единообразно).
- **Inline-комментарии** в нетривиальных местах: формирование строки подписи, логика идемпотентности, работа с транзакциями БД, обработка гонок (`IntegrityError`).
- Комментарии объясняют **«почему»**, а не пересказывают **«что»** (не дублировать очевидный код).
- Бизнес-правила из ТЗ помечать ссылкой/пояснением (например: `# Идемпотентность: ТЗ требует одно начисление на transaction_id`).
- Типизация (type hints) везде — как часть самодокументируемости.

---

## 10. Файл `CLAUDE.md` (обязательно создать)

Отдельный файл `CLAUDE.md` в корне с гайдлайнами проекта. Что включить:

- **Назначение проекта** и краткое описание стека.
- **Структура репозитория** (карта директорий из раздела 1).
- **Команды**: запуск, тесты, линтеры, миграции, форматирование.
  - `docker compose up`, `pytest`, `ruff check`, `ruff format`/`black`, `mypy`, `alembic upgrade head`, `alembic revision --autogenerate`.
- **Соглашения и best practices Python**:
  - PEP8, type hints обязательны, `ruff` + `black` + `mypy`.
  - Никаких блокирующих (sync) вызовов в async-хендлерах.
  - Деньги — только `Decimal`/`Numeric`, не `float`.
  - Секреты — только через ENV, не в коде.
- **Best practices Sanic**:
  - Приложение через **app factory** (`create_app`), Blueprints для группировки роутов.
  - Бизнес-логику — в сервисы, не в хендлеры (тонкие контроллеры).
  - Подключения к БД/пулы — через `app.ctx` и слушатели `before_server_start` / `after_server_stop`.
  - Валидация ввода через Pydantic-схемы; единый формат ошибок через error handlers.
  - Сессия БД — одна на запрос, закрывать в middleware.
- **Правила работы с БД** (async SQLAlchemy, паттерн repository).
- **Гайд по тестам** (как запускать, где фикстуры).
- **Стиль комментариев/докстрингов** (из раздела 9).
- **Definition of Done** для PR/задачи.

> Цель `CLAUDE.md` — чтобы любой разработчик (или AI-ассистент) сразу понимал, как писать код «по бест-практисам Sanic и Python» в этом репозитории.

---

## 11. Тестирование

- `sanic-testing` (`app.test_client` / `ReusableClient`) для интеграционных тестов роутов.
- Отдельная тестовая БД (контейнер или схема), фикстуры в `conftest.py`, откат транзакций между тестами.
- Обязательные сценарии:
  - юнит: генерация и проверка подписи (валидная/невалидная);
  - вебхук: валидная подпись → счёт пополнен; невалидная → ошибка;
  - **идемпотентность**: два одинаковых `transaction_id` → одно начисление;
  - автосоздание счёта, если его нет;
  - login (успех/неуспех), доступ к `/users/me`;
  - ролевой доступ: обычный юзер не может в admin-роуты;
  - admin CRUD пользователей.

---

## 12. README.md (инструкция запуска)

- Краткое описание проекта и эндпоинтов.
- **Запуск через Docker Compose**: `cp .env.example .env` → `docker compose up --build`. Миграции и seed применяются автоматически.
- **Запуск без Docker**: поднять PostgreSQL 18 локально, установить uv, `uv sync` (создаёт venv и ставит зависимости из `uv.lock`), выставить ENV, `uv run alembic upgrade head`, `uv run sanic app.server:create_app --factory`.
- **Дефолтные учётки** (из seed-миграции): email/password пользователя и админа.
- Примеры запросов (`curl`) к login и вебхуку (с готовой подписью).

---

## 13. Порядок выполнения (по дням, ~5 дней)

1. **День 1** — каркас: структура, `config`, Docker Compose, подключение к БД, app factory, `CLAUDE.md`, `README` (черновик).
2. **День 2** — модели, Alembic initial + seed-миграция, репозитории.
3. **День 3** — auth (хеш, JWT, middleware), роуты пользователя и админа.
4. **День 4** — подпись + вебхук + идемпотентность (ядро ТЗ), сервис платежей.
5. **День 5** — тесты, комментарии/докстрینги, линтеры, финальный README, проверка `docker compose up` с нуля, публикация на GitHub.

---

## 14. Возможные улучшения (отметить в README, не обязательны)

- Refresh-токены, rate limiting на login/вебхук.
- Логирование (structlog) и request-id.
- Pagination для списков.
- OpenAPI/Swagger (Sanic-ext автодокументация).
- CI (GitHub Actions): lint + tests на каждый push.
