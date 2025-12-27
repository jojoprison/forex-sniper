from __future__ import annotations

import asyncio
from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from api.config.logging import get_logger
from api.trading.constants import SUPPORTED_SYMBOLS

logger = get_logger(__name__)


@shared_task(name="api.trading.tasks.sync_historical_data")
def sync_historical_data(symbol: str | None = None) -> dict:
    """Синхронизировать исторические данные с cTrader.

    Args:
        symbol: Символ для синхронизации (или все если None)

    """
    from api.trading.services.ctrader import CTraderClient

    symbols = [symbol] if symbol else list(SUPPORTED_SYMBOLS)
    results = {}

    for sym in symbols:
        try:
            client = CTraderClient()
            count = asyncio.run(
                client.fetch_historical_candles(sym, limit=50000)
            )
            results[sym] = {"status": "success", "count": count}
            logger.info("historical_sync_completed", symbol=sym, count=count)
        except Exception as e:
            results[sym] = {"status": "error", "error": str(e)}
            logger.exception("historical_sync_failed", symbol=sym, error=str(e))

    return results


@shared_task(name="api.trading.tasks.recalculate_levels")
def recalculate_levels(symbol: str | None = None) -> dict:
    """Пересчитать уровни поддержки/сопротивления.

    Args:
        symbol: Символ для пересчёта (или все если None)

    """
    from api.trading.services.levels import LevelService

    symbols = [symbol] if symbol else list(SUPPORTED_SYMBOLS)
    results = {}

    for sym in symbols:
        try:
            result = asyncio.run(LevelService.recalculate_levels(sym))
            results[sym] = {"status": "success", **result}
            logger.info("levels_recalculated", symbol=sym, result=result)
        except Exception as e:
            results[sym] = {"status": "error", "error": str(e)}
            logger.exception(
                "levels_recalculation_failed", symbol=sym, error=str(e)
            )

    return results


@shared_task(name="api.trading.tasks.cleanup_old_events")
def cleanup_old_events(days: int = 7) -> dict:
    """Очистить старые события из EventLog.

    Args:
        days: Удалить события старше N дней

    """
    from api.trading.models import EventLog

    cutoff = timezone.now() - timedelta(days=days)
    deleted_count, _ = EventLog.objects.filter(created_at__lt=cutoff).delete()

    logger.info(
        "events_cleanup_completed", deleted_count=deleted_count, days=days
    )

    return {"deleted": deleted_count, "cutoff": str(cutoff)}


@shared_task(name="api.trading.tasks.start_live_feed")
def start_live_feed(symbol: str) -> dict:
    """Запустить live feed для символа.

    Args:
        symbol: Символ для подписки

    """
    from api.trading.services.ctrader import CTraderClient

    try:
        client = CTraderClient()
        asyncio.run(client.subscribe_live(symbol))
        return {"status": "started", "symbol": symbol}
    except Exception as e:
        logger.exception("live_feed_start_failed", symbol=symbol, error=str(e))
        return {"status": "error", "symbol": symbol, "error": str(e)}
