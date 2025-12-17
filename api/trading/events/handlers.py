from __future__ import annotations

from typing import TYPE_CHECKING

from api.config.logging import get_logger
from api.trading.events.publisher import event_publisher
from api.trading.events.types import CandleReceived, LevelUpdated
from api.trading.services.candles import CandleService
from api.trading.services.levels import LevelService

if TYPE_CHECKING:
    pass

logger = get_logger(__name__)


async def handle_candle_received(event: CandleReceived) -> None:
    """Обработчик события CandleReceived.

    1. Сохраняет свечу в БД
    2. Проверяет пробой уровней
    3. Публикует событие в WebSocket
    """
    logger.info(
        "handling_candle_received",
        event_id=event.event_id,
        symbol=event.symbol,
        timestamp=str(event.candle_timestamp),
    )

    await CandleService.save_candle(
        symbol=event.symbol,
        timestamp=event.candle_timestamp.isoformat(),
        open_price=event.open,
        high=event.high,
        low=event.low,
        close=event.close,
        volume=event.volume,
    )

    broken_levels = await LevelService.check_level_breakout(
        symbol=event.symbol,
        current_price=event.close,
        current_time=event.candle_timestamp,
    )

    channel = f"trading_{event.symbol.upper()}"
    await event_publisher.publish(channel, event, persist=False)

    for level_info in broken_levels:
        level_event = LevelUpdated(
            correlation_id=event.correlation_id,
            symbol=event.symbol,
            level_id=level_info["id"],
            level_type=level_info["level_type"],
            price=level_info["price"],
            is_active=level_info["action"] != "deactivated",
            action=level_info["action"],
        )
        await event_publisher.publish(channel, level_event)


async def handle_level_updated(event: LevelUpdated) -> None:
    """Обработчик события LevelUpdated.

    Публикует событие в WebSocket.
    """
    logger.info(
        "handling_level_updated",
        event_id=event.event_id,
        symbol=event.symbol,
        level_type=event.level_type,
        action=event.action,
    )

    channel = f"trading_{event.symbol.upper()}"
    await event_publisher.publish(channel, event)
