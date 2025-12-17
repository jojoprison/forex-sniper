from __future__ import annotations

from typing import TYPE_CHECKING

from asgiref.sync import sync_to_async
from channels.layers import get_channel_layer

from api.config.logging import get_logger

if TYPE_CHECKING:
    from api.trading.events.types import BaseEvent

logger = get_logger(__name__)


class EventPublisher:
    """Publisher событий в Redis Pub/Sub + сохранение в БД (Dual Write)."""

    def __init__(self) -> None:
        self.channel_layer = get_channel_layer()

    async def publish(
        self,
        channel: str,
        event: "BaseEvent",
        *,
        persist: bool = True,
    ) -> None:
        """Опубликовать событие.

        Args:
            channel: Канал для публикации (например, "trading_EURUSD")
            event: Событие для публикации
            persist: Сохранять ли в БД (по умолчанию True)
        """
        event_data = event.model_dump(mode="json")

        logger.info(
            "event_publishing",
            event_id=event.event_id,
            correlation_id=event.correlation_id,
            event_type=event.__class__.__name__,
            channel=channel,
        )

        await self.channel_layer.group_send(
            channel,
            {
                "type": self._get_handler_name(event),
                "event_id": event.event_id,
                "data": event_data,
            },
        )

        if persist:
            await self._persist_event(event)

        logger.info(
            "event_published",
            event_id=event.event_id,
            event_type=event.__class__.__name__,
            channel=channel,
            persisted=persist,
        )

    async def _persist_event(self, event: "BaseEvent") -> None:
        """Сохранить событие в БД для персистентности."""
        from api.trading.models import EventLog

        await sync_to_async(EventLog.objects.create)(
            event_id=event.event_id,
            correlation_id=event.correlation_id,
            event_type=event.__class__.__name__,
            source=event.source,
            payload=event.model_dump(mode="json"),
        )

    def _get_handler_name(self, event: "BaseEvent") -> str:
        """Получить имя handler'а для события."""
        from api.trading.events.types import CandleReceived, LevelUpdated

        if isinstance(event, CandleReceived):
            return "candle_update"
        if isinstance(event, LevelUpdated):
            return "level_update"
        return "generic_update"


event_publisher = EventPublisher()
