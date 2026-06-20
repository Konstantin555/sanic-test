"""Фабрика приложения Sanic.

:func:`create_app` собирает приложение: загружает конфигурацию, подключает
sanic-ext (валидация, DI, OpenAPI/Swagger), регистрирует обработчики ошибок,
управляет жизненным циклом подключения к БД и открывает сессию БД на каждый
HTTP-запрос.

Запуск (factory-режим)::

    uv run sanic app.server:create_app --factory --host 0.0.0.0 --port 8000
"""

from __future__ import annotations

from sanic import Request, Sanic
from sanic.response import HTTPResponse

from app.api import register_blueprints
from app.config import Settings, get_settings
from app.db.engine import create_engine, create_sessionmaker
from app.types import App
from app.utils.errors import register_error_handlers


def create_app(settings: Settings | None = None) -> App:
    """Создать и сконфигурировать экземпляр Sanic-приложения.

    :param settings: настройки приложения; если не переданы — читаются из ENV
        через :func:`app.config.get_settings` (удобно подменять в тестах).
    :returns: готовое к запуску приложение Sanic.
    """
    # Sanic CLI в режиме --factory вызывает create_app, передавая первым
    # аргументом свой argparse.Namespace. Принимаем только настоящий объект
    # Settings; во всех остальных случаях читаем конфигурацию из ENV.
    if not isinstance(settings, Settings):
        settings = get_settings()

    app = Sanic("sanic-payments")

    # Кладём настройки в app.config, чтобы они были доступны как request.app.config.
    app.config.DEBUG = settings.debug
    # Метаданные для авто-генерируемой OpenAPI-документации (sanic-ext).
    app.config.API_TITLE = "Sanic Payments API"
    app.config.API_VERSION = "0.1.0"

    # Сохраняем объект настроек целиком для доступа из хендлеров/сервисов.
    app.ctx.settings = settings

    _register_lifecycle(app, settings)
    _register_db_session_middleware(app)
    register_error_handlers(app)
    register_blueprints(app)

    return app


def _register_lifecycle(app: App, settings: Settings) -> None:
    """Настроить создание/освобождение ресурсов БД на старте/остановке сервера."""

    @app.before_server_start
    async def setup_db(app: App) -> None:
        """Создать async-движок и фабрику сессий при старте воркера."""
        engine = create_engine(settings.database_url, echo=settings.debug)
        app.ctx.db_engine = engine
        app.ctx.sessionmaker = create_sessionmaker(engine)

    @app.after_server_stop
    async def close_db(app: App) -> None:
        """Корректно закрыть пул соединений при остановке воркера."""
        await app.ctx.db_engine.dispose()


def _register_db_session_middleware(app: App) -> None:
    """Открывать сессию БД на каждый запрос и гарантированно закрывать её.

    Паттерн «сессия на запрос»: сессия живёт в ``request.ctx.session`` и
    доступна всем хендлерам/сервисам в рамках одного запроса. Коммит/rollback
    бизнес-операций выполняют сервисы явно; здесь мы лишь гарантируем закрытие.
    """

    @app.on_request
    async def open_session(request: Request) -> None:
        request.ctx.session = request.app.ctx.sessionmaker()

    @app.on_response
    async def close_session(request: Request, response: HTTPResponse) -> None:
        session = getattr(request.ctx, "session", None)
        if session is not None:
            await session.close()
