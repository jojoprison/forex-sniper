"""Redis Consumer для данных от cTrader Worker.

Слушает Redis Pub/Sub каналы и обрабатывает данные от ctrader_worker.
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

import redis.asyncio as aioredis
from django.conf import settings

from api.config.logging import get_logger
from api.trading.events.handlers import handle_candle_received
from api.trading.events.types import CandleReceived

if TYPE_CHECKING:
    from redis.asyncio import Redis

logger = get_logger(__name__)

# Redis channels (must match ctrader_worker/config.py)
CANDLE_CHANNEL = "ctrader:candles"
STATUS_CHANNEL = "ctrader:status"


class CTraderRedisConsumer:
    """Consumer для получения данных от cTrader Worker через Redis."""

    def __init__(self) -> None:
        self._running = False
        self._redis: Redis | None = None
        self._pubsub = None
        self._listen_task: asyncio.Task | None = None

    async def start(self) -> None:
        """Запустить consumer."""
        redis_url = getattr(settings, "REDIS_URL", "redis://redis:6379/0")
        self._redis = aioredis.from_url(redis_url, decode_responses=True)
        self._pubsub = self._redis.pubsub()

        await self._pubsub.subscribe(CANDLE_CHANNEL, STATUS_CHANNEL)
        self._running = True

        logger.info(
            "ctrader_consumer_started",
            channels=[CANDLE_CHANNEL, STATUS_CHANNEL],
        )

        self._listen_task = asyncio.create_task(self._listen())

    async def stop(self) -> None:
        """Остановить consumer."""
        self._running = False

        if self._pubsub:
            await self._pubsub.unsubscribe()
            await self._pubsub.close()

        if self._redis:
            await self._redis.close()

        logger.info("ctrader_consumer_stopped")

    async def _listen(self) -> None:
        """Слушать сообщения из Redis."""
        try:
            while self._running:
                message = await self._pubsub.get_message(
                    ignore_subscribe_messages=True,
                    timeout=1.0,
                )

                if message is None:
                    continue

                channel = message.get("channel")
                data = message.get("data")

                if not data:
                    continue

                try:
                    payload = json.loads(data)
                except json.JSONDecodeError:
                    logger.warning(
                        "ctrader_consumer_invalid_json",
                        channel=channel,
                    )
                    continue

                if channel == CANDLE_CHANNEL:
                    await self._handle_candle(payload)
                elif channel == STATUS_CHANNEL:
                    await self._handle_status(payload)

        except asyncio.CancelledError:
            logger.info("ctrader_consumer_cancelled")
        except Exception:
            logger.exception("ctrader_consumer_error")

    async def _handle_candle(self, data: dict) -> None:
        """Обработать свечу от cTrader Worker."""
        try:
            event = CandleReceived(
                event_id=data.get("event_id"),
                source="ctrader",
                symbol=data["symbol"],
                candle_timestamp=datetime.fromisoformat(data["timestamp"]),
                open=Decimal(data["open"]),
                high=Decimal(data["high"]),
                low=Decimal(data["low"]),
                close=Decimal(data["close"]),
                volume=data["volume"],
            )

            await handle_candle_received(event)

            logger.debug(
                "ctrader_candle_processed",
                symbol=event.symbol,
                timestamp=str(event.candle_timestamp),
            )

        except (KeyError, ValueError) as e:
            logger.warning(
                "ctrader_candle_parse_error",
                error=str(e),
                data=data,
            )

    async def _handle_status(self, data: dict) -> None:
        """Обработать статус от cTrader Worker."""
        status = data.get("status")
        logger.info(
            "ctrader_worker_status",
            status=status,
            **{k: v for k, v in data.items() if k != "status"},
        )


# Singleton instance
_consumer: CTraderRedisConsumer | None = None


async def get_ctrader_consumer() -> CTraderRedisConsumer:
    """Получить singleton instance consumer."""
    global _consumer
    if _consumer is None:
        _consumer = CTraderRedisConsumer()
    return _consumer


async def start_ctrader_consumer() -> None:
    """Запустить cTrader consumer."""
    consumer = await get_ctrader_consumer()
    await consumer.start()


async def stop_ctrader_consumer() -> None:
    """Остановить cTrader consumer."""
    global _consumer
    if _consumer:
        await _consumer.stop()
        _consumer = None
