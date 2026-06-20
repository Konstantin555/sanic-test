"""Общие типовые псевдонимы проекта.

``App`` — параметризованный тип Sanic-приложения. Используем единый псевдоним,
чтобы аннотации были короткими и удовлетворяли mypy (strict требует явных
параметров обобщённых типов).
"""

from __future__ import annotations

from types import SimpleNamespace

from sanic import Sanic
from sanic.config import Config

type App = Sanic[Config, SimpleNamespace]
