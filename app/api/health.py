"""Health-check роут.

Используется для проверки, что приложение запущено и имеет рабочее соединение
с базой данных (например, в healthcheck'ах Docker/оркестратора).
"""

from __future__ import annotations

from sanic import Blueprint, Request
from sanic import json as json_response
from sanic.response import JSONResponse
from sqlalchemy import text

health_bp = Blueprint("health")


@health_bp.get("/health")
async def health(request: Request) -> JSONResponse:
    """Проверка живости приложения и доступности БД.

    Выполняет тривиальный ``SELECT 1`` через сессию текущего запроса: если БД
    недоступна, запрос упадёт и обработчик ошибок вернёт 5xx.

    :returns: ``{"status": "ok"}`` при успехе.
    """
    await request.ctx.session.execute(text("SELECT 1"))
    return json_response({"status": "ok"})
