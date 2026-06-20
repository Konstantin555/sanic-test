"""Единый формат ошибок и регистрация обработчиков исключений.

Цель — чтобы клиент всегда получал предсказуемый JSON вида
``{"error": {"message": ..., "status": ...}}`` вместо HTML-страниц Sanic
или сырых трейсбэков.
"""

from __future__ import annotations

from sanic import Request
from sanic import json as json_response
from sanic.exceptions import SanicException
from sanic.log import logger
from sanic.response import JSONResponse

from app.types import App


def _error_payload(message: str, status: int) -> dict[str, object]:
    """Сформировать тело JSON-ошибки в едином формате."""
    return {"error": {"message": message, "status": status}}


def register_error_handlers(app: App) -> None:
    """Зарегистрировать обработчики исключений приложения.

    - :class:`SanicException` (и наследники: NotFound, Unauthorized, ...) →
      отдаём их штатный HTTP-код и сообщение.
    - Любое прочее исключение → 500 без утечки внутренних деталей.

    :param app: экземпляр Sanic-приложения.
    """

    @app.exception(SanicException)
    async def handle_sanic_exception(request: Request, exc: SanicException) -> JSONResponse:
        """Обработать «ожидаемые» HTTP-исключения Sanic."""
        status = getattr(exc, "status_code", 500)
        return json_response(_error_payload(str(exc), status), status=status)

    @app.exception(Exception)
    async def handle_unexpected_exception(request: Request, exc: Exception) -> JSONResponse:
        """Обработать непредвиденные исключения, не раскрывая внутренности."""
        # Подробности уходят в логи Sanic; клиенту — обобщённое сообщение.
        logger.exception("Unhandled exception: %s", exc)
        return json_response(_error_payload("Internal Server Error", 500), status=500)
