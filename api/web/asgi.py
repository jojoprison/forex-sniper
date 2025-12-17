from __future__ import annotations

import asyncio
import os

from channels.routing import ProtocolTypeRouter, URLRouter
from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "api.config.settings")

django_asgi_app = get_asgi_application()

from api.trading.routing import websocket_urlpatterns  # noqa: E402
from api.trading.services.ctrader import has_ctrader_credentials  # noqa: E402

# Запускаем cTrader Redis consumer если есть credentials
if has_ctrader_credentials():
    from api.trading.services.ctrader_consumer import start_ctrader_consumer

    asyncio.get_event_loop().create_task(start_ctrader_consumer())

application = ProtocolTypeRouter(
    {
        "http": django_asgi_app,
        "websocket": URLRouter(websocket_urlpatterns),
    },
)
