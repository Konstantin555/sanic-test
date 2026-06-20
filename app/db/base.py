"""Декларативная база SQLAlchemy.

Все ORM-модели наследуются от :class:`Base`. Метаданные ``Base.metadata``
используются Alembic как источник целевой схемы при автогенерации миграций.
"""

from __future__ import annotations

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Базовый класс для всех ORM-моделей проекта (стиль SQLAlchemy 2.0)."""
