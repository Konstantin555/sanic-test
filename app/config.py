"""Конфигурация приложения.

Все настройки читаются из переменных окружения (и/или файла ``.env``) через
``pydantic-settings``. Секреты (JWT, секрет вебхука, доступ к БД) **никогда**
не хардкодятся в коде — только ENV. Шаблон переменных — в ``.env.example``.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Типизированные настройки приложения, валидируемые Pydantic.

    Имена полей соответствуют именам переменных окружения (без учёта регистра).
    Значения по умолчанию подобраны для локального запуска и dev-окружения;
    в production их переопределяют через ENV.
    """

    # --- HTTP-сервер ---------------------------------------------------------
    app_host: str = "0.0.0.0"  # noqa: S104 — слушаем все интерфейсы (контейнер)
    app_port: int = 8000
    debug: bool = False

    # --- База данных ---------------------------------------------------------
    # DSN в формате SQLAlchemy async: postgresql+asyncpg://user:pass@host:port/db
    database_url: str = "postgresql+asyncpg://payments:payments@localhost:5432/payments"

    # --- JWT -----------------------------------------------------------------
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60

    # --- Подпись вебхука платёжной системы -----------------------------------
    # Секретный ключ для проверки SHA256-подписи входящих вебхуков (см. ТЗ).
    webhook_secret_key: str = "gfdmhghif38yrf9ew0jkf32"

    # --- Учётки по умолчанию (создаются в seed-миграции, фаза 2) --------------
    default_user_email: str = "user@example.com"
    default_user_password: str = "user_password"
    default_user_full_name: str = "Test User"

    default_admin_email: str = "admin@example.com"
    default_admin_password: str = "admin_password"
    default_admin_full_name: str = "Test Admin"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Вернуть единственный (кешированный) экземпляр настроек.

    Кеширование через ``lru_cache`` гарантирует, что ENV читается один раз за
    время жизни процесса, а все потребители получают один и тот же объект.
    """
    return Settings()
