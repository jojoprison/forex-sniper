from __future__ import annotations

from typing import TYPE_CHECKING

from asgiref.sync import sync_to_async
from django.utils import timezone as django_timezone

from api.config.application import TIME_ZONE
from api.config.logging import get_logger

if TYPE_CHECKING:
    from decimal import Decimal

logger = get_logger(__name__)

# Московская таймзона для отдачи клиентам
import zoneinfo
MOSCOW_TZ = zoneinfo.ZoneInfo(TIME_ZONE)


def _to_local_isoformat(dt) -> str:
    """Конвертировать datetime в локальную таймзону и вернуть isoformat."""
    if dt is None:
        return None
    if django_timezone.is_aware(dt):
        return dt.astimezone(MOSCOW_TZ).isoformat()
    return dt.isoformat()


class CandleService:
    """Service для работы со свечами."""

    @classmethod
    async def get_recent_candles(
        cls,
        symbol: str,
        limit: int = 100,
    ) -> list[dict]:
        """Получить последние N свечей для символа."""
        from api.trading.models import Candle

        candles = await sync_to_async(
            lambda: list(
                Candle.objects.filter(symbol=symbol.upper())
                .order_by("-timestamp")[:limit]
                .values(
                    "id",
                    "symbol",
                    "timestamp",
                    "open",
                    "high",
                    "low",
                    "close",
                    "volume",
                ),
            ),
        )()

        return [
            {
                "id": c["id"],
                "symbol": c["symbol"],
                "timestamp": _to_local_isoformat(c["timestamp"]),
                "open": str(c["open"]),
                "high": str(c["high"]),
                "low": str(c["low"]),
                "close": str(c["close"]),
                "volume": c["volume"],
            }
            for c in reversed(candles)
        ]

    @classmethod
    async def save_candle(
        cls,
        symbol: str,
        timestamp: str,
        open_price: Decimal,
        high: Decimal,
        low: Decimal,
        close: Decimal,
        volume: int,
    ) -> dict:
        """Сохранить свечу в БД."""
        from datetime import datetime

        from api.trading.models import Candle

        ts = (
            datetime.fromisoformat(timestamp)
            if isinstance(timestamp, str)
            else timestamp
        )

        candle, created = await sync_to_async(Candle.objects.update_or_create)(
            symbol=symbol.upper(),
            timestamp=ts,
            defaults={
                "open": open_price,
                "high": high,
                "low": low,
                "close": close,
                "volume": volume,
            },
        )

        logger.info(
            "candle_saved",
            symbol=symbol,
            timestamp=str(ts),
            created=created,
        )

        return {
            "id": candle.id,
            "symbol": candle.symbol,
            "timestamp": _to_local_isoformat(candle.timestamp),
            "open": str(candle.open),
            "high": str(candle.high),
            "low": str(candle.low),
            "close": str(candle.close),
            "volume": candle.volume,
        }
