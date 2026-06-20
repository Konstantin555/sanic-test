# Sanic для джангиста: основные принципы и отличия

Шпаргалка для разработчика, который хорошо знает Django и впервые берётся за Sanic.
Главная идея: **Sanic — это не Django**. Это микрофреймворк (ближе к Flask/FastAPI), асинхронный «из коробки», без «батареек». Многое, что в Django даётся бесплатно (ORM, миграции, admin, формы, auth), в Sanic вы подключаете сами.

---

## 1. Философия: «батарейки в комплекте» vs «собери сам»

| | Django | Sanic |
|---|--------|-------|
| Тип | Full-stack «всё включено» | Микрофреймворк |
| ORM | Свой (Django ORM) | **Нет**. Берёте SQLAlchemy / Tortoise / любой |
| Миграции | `manage.py makemigrations` | **Нет**. Alembic (для SQLAlchemy) |
| Admin-панель | Есть | **Нет** |
| Формы/валидация | Forms, ModelForms | **Нет**. Pydantic / dataclasses |
| Auth/сессии | Встроенный `django.contrib.auth` | **Нет**. JWT/самописно |
| Шаблоны | DTL | Не нужны для REST (можно Jinja2) |
| Модель работы | Синхронная (WSGI), async частично | **Async-first (ASGI/собственный сервер)** |

Вывод: в Sanic вы осознанно выбираете и собираете компоненты. Это даёт гибкость и скорость, но требует дисциплины (отсюда — слоистая архитектура и `CLAUDE.md`).

---

## 2. Async-first — самое главное отличие

Django исторически синхронный (один запрос = один поток/воркер; ORM-запрос блокирует поток). Sanic построен на `asyncio`: **все хендлеры — корутины**.

```python
# Django view
def my_view(request):
    user = User.objects.get(id=1)   # блокирующий вызов — это норма
    return JsonResponse({"id": user.id})

# Sanic handler
async def my_view(request):
    user = await user_repo.get(1)   # await обязателен, всё неблокирующее
    return json({"id": user.id})
```

**Правило №1, которое чаще всего нарушают джангисты:** в async-хендлере **нельзя** делать блокирующие вызовы — синхронный ORM, `requests.get()`, `time.sleep()`, тяжёлый CPU-расчёт. Один блокирующий вызов «вешает» весь event loop и убивает преимущество асинхронности.

- HTTP-клиент: `httpx`/`aiohttp`, не `requests`.
- БД: async-драйвер (`asyncpg`) + async-ORM (SQLAlchemy async / Tortoise), не синхронный Django ORM.
- Сон: `await asyncio.sleep()`, не `time.sleep()`.
- Тяжёлый CPU: выносить в `run_in_executor` / отдельный пул.

---

## 3. Точка входа: app factory вместо `settings.py` + `manage.py`

В Django приложение «магически» собирается через `settings.py`, `INSTALLED_APPS`, `urls.py` и `manage.py runserver`. В Sanic вы **явно создаёте объект приложения**:

```python
from sanic import Sanic

def create_app() -> Sanic:
    app = Sanic("payments")
    app.blueprint(api)              # регистрация роутов
    app.config.update(...)          # конфиг
    return app
```

Запуск:
```bash
sanic app.server:create_app --factory --host 0.0.0.0 --port 8000
```

Нет `manage.py`, нет автодискавери приложений. Всё, что должно попасть в приложение, вы регистрируете руками.

---

## 4. Роутинг: декораторы и Blueprints вместо `urls.py`

В Django маршруты централизованы в `urls.py` (`path(...)`). В Sanic — декораторы прямо на функциях, а группировка через **Blueprints** (аналог Django `include()` / отдалённо — приложений).

```python
from sanic import Blueprint, json

bp = Blueprint("users", url_prefix="/users")

@bp.get("/me")
async def me(request):
    return json({"id": request.ctx.user.id})

# параметры пути с типом
@bp.get("/<user_id:int>")
async def get_user(request, user_id: int):
    ...
```

- Параметры пути: `<name:type>` (`int`, `str`, `uuid`, ...) — приходят аргументами в функцию, а не через `kwargs['user_id']`.
- Blueprints можно объединять в группы (`Blueprint.group`) с общим префиксом/мидлварями.

---

## 5. Request / Response — другие объекты

| Задача | Django | Sanic |
|--------|--------|-------|
| Тело JSON | `json.loads(request.body)` | `request.json` (уже распарсен) |
| Query-параметры | `request.GET['x']` | `request.args.get("x")` |
| Form | `request.POST` | `request.form` |
| Заголовки | `request.headers['X']` | `request.headers.get("X")` |
| Вернуть JSON | `JsonResponse({...})` | `from sanic import json; json({...})` |
| Текст/HTML | `HttpResponse(...)` | `text(...)`, `html(...)`, `raw(...)` |
| Статус | `JsonResponse(.., status=201)` | `json({...}, status=201)` |

Своё состояние на запрос/приложение кладут в **контексты**:
- `request.ctx` — данные на время запроса (например, `request.ctx.user`, сессия БД).
- `app.ctx` — глобальные ресурсы приложения (пул БД, http-клиент).

В Django вы привыкли вешать атрибуты на `request` или использовать middleware — здесь это узаконено через `ctx`.

---

## 6. Middleware и жизненный цикл

Django middleware — классы с `__call__`/хуками. В Sanic middleware — это функции, регистрируемые на фазу `request` (до хендлера) или `response` (после):

```python
@app.on_request
async def attach_user(request):
    request.ctx.user = await resolve_user(request)   # как Django auth middleware

@app.on_response
async def add_header(request, response):
    response.headers["X-App"] = "payments"
```

**Listeners** (события сервера) — аналог `AppConfig.ready()` / сигналов запуска, но для асинхронных ресурсов:

```python
@app.before_server_start
async def setup_db(app, loop):
    app.ctx.db_engine = create_async_engine(DATABASE_URL)

@app.after_server_stop
async def close_db(app, loop):
    await app.ctx.db_engine.dispose()
```

Здесь создают/закрывают пулы соединений — то, что в Django скрыто внутри фреймворка.

---

## 7. Работа с БД: ORM не входит в комплект

Это самый большой ментальный сдвиг. В Django модель — это ORM + миграции + admin одновременно. В Sanic вы:

1. Выбираете ORM сами (в этом проекте — **SQLAlchemy 2.0 async**).
2. Описываете модели отдельно от фреймворка.
3. Управляете миграциями через **Alembic** (`alembic revision --autogenerate`, `alembic upgrade head`) — нет `makemigrations/migrate`.
4. Сами управляете жизненным циклом сессии (обычно — одна сессия на запрос, открыли в middleware, закрыли после).

```python
# SQLAlchemy async, паттерн "сессия на запрос"
@app.on_request
async def open_session(request):
    request.ctx.session = AsyncSession(app.ctx.db_engine)

@app.on_response
async def close_session(request, response):
    await request.ctx.session.close()
```

Нет `Model.objects.filter(...)` — есть `select(Model).where(...)` + `await session.execute(...)`.

---

## 8. Валидация и сериализация: Pydantic вместо forms/DRF-сериализаторов

Нет встроенных Forms и нет аналога DRF из коробки. Валидацию входных данных и сериализацию ответа делают через **Pydantic** (или `sanic-ext`, который умеет валидировать по dataclass/Pydantic):

```python
from pydantic import BaseModel

class WebhookIn(BaseModel):
    transaction_id: str
    user_id: int
    account_id: int
    amount: Decimal
    signature: str

@bp.post("/webhook/payment")
async def webhook(request):
    data = WebhookIn(**request.json)   # ValidationError → 400
    ...
```

---

## 9. Обработка ошибок

В Django исключения превращаются в ответы middleware/`handler500`. В Sanic — поднимаете исключения из `sanic.exceptions` или регистрируете обработчики:

```python
from sanic.exceptions import Unauthorized, NotFound

raise Unauthorized("Bad credentials")     # → 401 автоматически

@app.exception(ValidationError)
async def on_validation(request, exc):
    return json({"error": str(exc)}, status=400)
```

Удобно сделать единый формат JSON-ошибок (особенно для REST) через `@app.exception(Exception)`.

---

## 10. Конфигурация: ENV вместо `settings.py`

Нет глобального `settings.py` с `from django.conf import settings`. Конфиг кладут в `app.config` (можно из ENV-переменных, файла, объекта). В этом проекте — `pydantic-settings`, читающий из ENV/`.env`. Секреты (JWT, `WEBHOOK_SECRET_KEY`, `DATABASE_URL`) — только через окружение.

```python
app.config.update(settings.model_dump())
# доступ: request.app.config.WEBHOOK_SECRET_KEY
```

---

## 11. Сервер и масштабирование

- Django обычно: `gunicorn`/`uwsgi` (WSGI) + воркеры-процессы.
- Sanic имеет **собственный production-сервер** на `asyncio`/`uvloop` и сам управляет несколькими воркер-процессами (`workers=N` / `--workers`). ASGI-режим (запуск под uvicorn) тоже поддерживается.
- Конкурентность достигается event loop'ом внутри воркера + несколькими воркерами, а не пулом потоков на запрос.

---

## 12. Тестирование: `sanic-testing` вместо Django `TestCase`/`Client`

- Нет `django.test.Client` и `manage.py test`. Используют пакет **`sanic-testing`** + `pytest`.
- `app.test_client` / `ReusableClient` делают тестовые запросы к приложению без поднятия реального сокета.
- БД для тестов и фикстуры вы настраиваете сами (`conftest.py`), отката транзакций «как в Django TestCase» бесплатно нет — организуете руками.

---

## 13. Чего в Sanic просто нет (и чем заменить)

| Django-функция | Замена в Sanic-проекте |
|----------------|------------------------|
| ORM | SQLAlchemy 2.0 (async) |
| `makemigrations`/`migrate` | Alembic |
| `django.contrib.auth`, сессии | JWT + bcrypt/argon2, своё middleware |
| Admin-панель | Нет (свои admin-роуты) |
| Forms / DRF-сериализаторы | Pydantic |
| `settings.py` | `app.config` + ENV (pydantic-settings) |
| Signals | Listeners / `@app.signal` |
| `urls.py` | Декораторы + Blueprints |
| Management-команды | Обычные скрипты / CLI |

---

## 14. Чек-лист «не наступить на грабли» для джангиста

- [ ] Все хендлеры — `async def`, все I/O — через `await`.
- [ ] Ни одного блокирующего вызова в event loop (`requests`, sync ORM, `time.sleep`).
- [ ] Приложение собирается явно (app factory), роуты регистрируются вручную через Blueprints.
- [ ] Сессия БД — одна на запрос, открыта в middleware, закрыта после ответа.
- [ ] Конфиг и секреты — из ENV, а не хардкод.
- [ ] Бизнес-логика — в сервисах, хендлеры тонкие (нет «жирных вьюх»).
- [ ] Валидация ввода — Pydantic, не «доверять `request.json`».
- [ ] Ошибки — единый JSON-формат через exception handlers.
- [ ] Тесты — `sanic-testing` + `pytest`, фикстуры БД настраиваете сами.

---

### Короткое резюме
Django думает за вас и даёт готовое; Sanic даёт скорость и async, но просит собрать инфраструктуру самому и **строго соблюдать асинхронность**. Перенос привычек «синхронного ORM прямо во вьюхе» — главная ошибка. Думайте слоями (роут → сервис → репозиторий) и про event loop.
