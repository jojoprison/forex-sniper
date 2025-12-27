from __future__ import annotations

from django.urls import path

from api.trading.consumers import MultiTradingConsumer, TradingConsumer

websocket_urlpatterns = [
    path("ws/trading/", MultiTradingConsumer.as_asgi()),
    path("ws/trading/<str:symbol>/", TradingConsumer.as_asgi()),
]
