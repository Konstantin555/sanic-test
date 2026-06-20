"""Создание async-движка и фабрики сессий SQLAlchemy.

Движок (engine) и ``sessionmaker`` создаются один раз на старте приложения
(см. ``app.server``) и переиспользуются: engine держит пул соединений к
PostgreSQL, а каждая HTTP-запрос-сессия открывается из общей фабрики.
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)


def create_engine(database_url: str, *, echo: bool = False) -> AsyncEngine:
    """Создать async-движок SQLAlchemy.

    :param database_url: DSN вида ``postgresql+asyncpg://...``.
    :param echo: логировать ли SQL (полезно при отладке; в проде выключено).
    :returns: настроенный :class:`AsyncEngine` с пулом соединений.
    """
    return create_async_engine(
        database_url,
        echo=echo,
        pool_pre_ping=True,  # проверять «живость» соединения перед выдачей из пула
    )


def create_sessionmaker(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Создать фабрику async-сессий, привязанную к движку.

    ``expire_on_commit=False`` — чтобы ORM-объекты оставались доступными после
    коммита (иначе обращение к атрибутам после commit инициирует новый запрос,
    что в async-коде приводит к ошибкам lazy-load).

    :param engine: ранее созданный :class:`AsyncEngine`.
    :returns: фабрика :class:`AsyncSession`.
    """
    return async_sessionmaker(
        bind=engine,
        expire_on_commit=False,
        autoflush=False,
    )
