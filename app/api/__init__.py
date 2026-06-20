"""HTTP-роуты приложения, сгруппированные в Blueprints.

На фазе 1 регистрируется только health-check. Остальные blueprints
(auth, users, accounts, webhook) подключаются на последующих фазах через
:func:`register_blueprints`.
"""

from __future__ import annotations

from app.api.health import health_bp
from app.types import App


def register_blueprints(app: App) -> None:
    """Зарегистрировать все blueprints приложения.

    Единая точка регистрации роутов: по мере роста проекта сюда добавляются
    новые blueprints (auth, users, webhook и т.д.), а ``server.create_app``
    остаётся неизменным.

    :param app: экземпляр Sanic-приложения.
    """
    app.blueprint(health_bp)
