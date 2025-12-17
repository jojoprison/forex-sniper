from __future__ import annotations

from os import getenv

REDIS_HOST = getenv("REDIS_HOST", "redis")
REDIS_PORT = getenv("REDIS_PORT", "6379")

CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {
            "hosts": [(REDIS_HOST, int(REDIS_PORT))],
            "capacity": 1500,
            "expiry": 10,
        },
    },
}

ASGI_APPLICATION = "api.web.asgi.application"
