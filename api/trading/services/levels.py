from __future__ import annotations

import zoneinfo
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

from asgiref.sync import sync_to_async
from django.utils import timezone as django_timezone

from api.config.application import TIME_ZONE
from api.config.logging import get_logger

if TYPE_CHECKING:
    from decimal import Decimal

    from api.trading.models import Candle

logger = get_logger(__name__)

MOSCOW_TZ = zoneinfo.ZoneInfo(TIME_ZONE)


def _to_local_isoformat(dt) -> str | None:
    """Конвертировать datetime в локальную таймзону и вернуть isoformat."""
    if dt is None:
        return None
    if django_timezone.is_aware(dt):
        return dt.astimezone(MOSCOW_TZ).isoformat()
    return dt.isoformat()

LOOKBACK_PERIODS = 60
BREAKOUT_CONTINUATION_MINUTES = 30


class LevelService:
    """Service для работы с уровнями поддержки/сопротивления.

    Алгоритм (из ТЗ):
    - Resistance: максимум, который превышает предыдущие и последующие 60 периодов
    - Support: минимум, который ниже предыдущих и последующих 60 периодов
    - Пробой: если цена превысила уровень → уровень продолжается ещё 30 минут
    """

    @classmethod
    async def get_active_levels(cls, symbol: str) -> list[dict]:
        """Получить активные уровни для символа."""
        from api.trading.models import SupportResistanceLevel

        levels = await sync_to_async(
            lambda: list(
                SupportResistanceLevel.objects.filter(
                    symbol=symbol.upper(),
                    is_active=True,
                )
                .order_by("-formed_at")
                .values(
                    "id",
                    "symbol",
                    "level_type",
                    "price",
                    "formed_at",
                    "broken_at",
                    "is_active",
                ),
            ),
        )()

        return [
            {
                "id": lv["id"],
                "symbol": lv["symbol"],
                "level_type": lv["level_type"],
                "price": str(lv["price"]),
                "formed_at": _to_local_isoformat(lv["formed_at"]),
                "broken_at": _to_local_isoformat(lv["broken_at"]),
                "is_active": lv["is_active"],
            }
            for lv in levels
        ]

    @classmethod
    def find_resistance_levels(
        cls,
        candles: list[Candle],
        lookback: int = LOOKBACK_PERIODS,
    ) -> list[tuple[Candle, Decimal]]:
        """Найти уровни сопротивления.

        Resistance: максимум, который превышает предыдущие и последующие N периодов.
        """
        levels = []

        for i in range(lookback, len(candles) - lookback):
            current = candles[i]
            current_high = current.high

            is_resistance = True
            for j in range(i - lookback, i + lookback + 1):
                if j == i:
                    continue
                if candles[j].high >= current_high:
                    is_resistance = False
                    break

            if is_resistance:
                levels.append((current, current_high))

        return levels

    @classmethod
    def find_support_levels(
        cls,
        candles: list[Candle],
        lookback: int = LOOKBACK_PERIODS,
    ) -> list[tuple[Candle, Decimal]]:
        """Найти уровни поддержки.

        Support: минимум, который ниже предыдущих и последующих N периодов.
        """
        levels = []

        for i in range(lookback, len(candles) - lookback):
            current = candles[i]
            current_low = current.low

            is_support = True
            for j in range(i - lookback, i + lookback + 1):
                if j == i:
                    continue
                if candles[j].low <= current_low:
                    is_support = False
                    break

            if is_support:
                levels.append((current, current_low))

        return levels

    @classmethod
    async def check_level_breakout(
        cls,
        symbol: str,
        current_price: Decimal,
        current_time: datetime,
    ) -> list[dict]:
        """Проверить пробой уровней.

        Если цена превысила уровень:
        - Устанавливаем broken_at = current_time
        - Уровень остаётся активным ещё 30 минут
        - После 30 минут деактивируется
        """
        from api.trading.models import SupportResistanceLevel

        broken_levels = []

        active_levels = await sync_to_async(
            lambda: list(
                SupportResistanceLevel.objects.filter(
                    symbol=symbol.upper(),
                    is_active=True,
                ),
            ),
        )()

        for level in active_levels:
            is_broken = False

            if (
                level.level_type == "resistance" and current_price > level.price
            ) or (
                level.level_type == "support" and current_price < level.price
            ):
                is_broken = True

            if is_broken and level.broken_at is None:
                level.broken_at = current_time
                await sync_to_async(level.save)()
                broken_levels.append(
                    {
                        "id": level.id,
                        "level_type": level.level_type,
                        "price": str(level.price),
                        "action": "broken",
                    },
                )
                logger.info(
                    "level_broken",
                    level_id=level.id,
                    level_type=level.level_type,
                    price=str(level.price),
                )

            elif level.broken_at is not None:
                expiry_time = level.broken_at + timedelta(
                    minutes=BREAKOUT_CONTINUATION_MINUTES,
                )
                if current_time >= expiry_time:
                    level.is_active = False
                    await sync_to_async(level.save)()
                    broken_levels.append(
                        {
                            "id": level.id,
                            "level_type": level.level_type,
                            "price": str(level.price),
                            "action": "deactivated",
                        },
                    )
                    logger.info(
                        "level_deactivated",
                        level_id=level.id,
                        level_type=level.level_type,
                    )

        return broken_levels

    @classmethod
    async def _check_historical_breakouts(
        cls,
        symbol: str,
        candles: list[Candle],
    ) -> int:
        """Проверить пробития уровней по историческим свечам.
        
        Для каждого активного уровня находим первую свечу после его формирования,
        которая пробила уровень.
        """
        from api.trading.models import SupportResistanceLevel

        active_levels = await sync_to_async(
            lambda: list(
                SupportResistanceLevel.objects.filter(
                    symbol=symbol.upper(),
                    is_active=True,
                    broken_at__isnull=True,
                ),
            ),
        )()

        if not active_levels or not candles:
            return 0

        # Создаём индекс свечей по timestamp для быстрого поиска
        candle_by_ts = {c.timestamp: c for c in candles}
        sorted_timestamps = sorted(candle_by_ts.keys())

        breakouts_count = 0

        for level in active_levels:
            # Находим свечи после формирования уровня
            for ts in sorted_timestamps:
                if ts <= level.formed_at:
                    continue

                candle = candle_by_ts[ts]
                is_broken = False

                if level.level_type == "resistance" and candle.high > level.price:
                    is_broken = True
                elif level.level_type == "support" and candle.low < level.price:
                    is_broken = True

                if is_broken:
                    level.broken_at = candle.timestamp
                    await sync_to_async(level.save)()
                    breakouts_count += 1
                    logger.info(
                        "historical_breakout_detected",
                        level_id=level.id,
                        level_type=level.level_type,
                        price=str(level.price),
                        broken_at=str(candle.timestamp),
                    )
                    break  # Уровень пробит, переходим к следующему

        return breakouts_count

    @classmethod
    async def recalculate_levels(cls, symbol: str) -> dict:
        """Пересчитать уровни для символа на основе всех свечей.
        
        Также проверяет пробития существующих уровней.
        """
        from api.trading.models import Candle, SupportResistanceLevel

        candles = await sync_to_async(
            lambda: list(
                Candle.objects.filter(symbol=symbol.upper()).order_by(
                    "timestamp"
                ),
            ),
        )()

        if len(candles) < LOOKBACK_PERIODS * 2 + 1:
            logger.warning(
                "not_enough_candles",
                symbol=symbol,
                count=len(candles),
                required=LOOKBACK_PERIODS * 2 + 1,
            )
            return {"resistance": 0, "support": 0}

        resistance_levels = cls.find_resistance_levels(candles)
        support_levels = cls.find_support_levels(candles)

        created_resistance = 0
        created_support = 0
        created_levels: list[tuple[int, str, str]] = []  # (id, level_type, price)

        for candle, price in resistance_levels:
            level, created = await sync_to_async(
                SupportResistanceLevel.objects.get_or_create,
            )(
                symbol=symbol.upper(),
                level_type="resistance",
                price=price,
                formed_at=candle.timestamp,
                defaults={"source_candle": candle},
            )
            if created:
                created_resistance += 1
                created_levels.append((level.id, "resistance", str(price)))

        for candle, price in support_levels:
            level, created = await sync_to_async(
                SupportResistanceLevel.objects.get_or_create,
            )(
                symbol=symbol.upper(),
                level_type="support",
                price=price,
                formed_at=candle.timestamp,
                defaults={"source_candle": candle},
            )
            if created:
                created_support += 1
                created_levels.append((level.id, "support", str(price)))

        # Публикуем события о созданных уровнях
        await cls._publish_created_levels(symbol, created_levels)

        # Проверяем пробития активных уровней по всем свечам после их формирования
        breakouts_count = await cls._check_historical_breakouts(symbol, candles)

        logger.info(
            "levels_recalculated",
            symbol=symbol,
            resistance_created=created_resistance,
            support_created=created_support,
            breakouts=breakouts_count,
        )

        return {
            "resistance": created_resistance,
            "support": created_support,
            "breakouts": breakouts_count,
        }

    @classmethod
    async def _publish_created_levels(
        cls,
        symbol: str,
        created_levels: list[tuple[int, str, str]],
    ) -> None:
        """Опубликовать события о созданных уровнях."""
        from decimal import Decimal

        from api.trading.events.publisher import event_publisher
        from api.trading.events.types import LevelUpdated

        channel = f"trading_{symbol.upper()}"

        for level_id, level_type, price in created_levels:
            event = LevelUpdated(
                symbol=symbol.upper(),
                level_id=level_id,
                level_type=level_type,
                price=Decimal(price),
                is_active=True,
                action="created",
            )
            await event_publisher.publish(channel, event)
