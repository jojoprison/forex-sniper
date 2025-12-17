"""Celery periodic tasks schedule.

This module holds Celery Beat schedule. Keep only scheduling concerns here,
so that tasks remain in their own modules under the relevant apps.

How to extend:
- Add a new entry to `beat_schedule` below.
- Use `crontab(...)` for calendar-based schedules, or `schedule(seconds)` for intervals.
- Optionally set `options={"queue": "<queue-name>"}` to route to a non-default queue.
"""

from __future__ import annotations

from celery.schedules import crontab

beat_schedule: dict[str, dict] = {
    # Every 10 minutes: sync LLM config cache
    "sync-llm-config-every-10-min": {
        "task": "api.ai.tasks.sync_llm_config_with_cache",
        "schedule": crontab(minute="*/10"),
    },
    # Trading: sync historical data every hour
    "sync-historical-every-hour": {
        "task": "api.trading.tasks.sync_historical_data",
        "schedule": crontab(minute=0),
        "options": {"queue": "trading"},
    },
    # Trading: recalculate levels every 5 minutes
    "recalculate-levels-every-5-min": {
        "task": "api.trading.tasks.recalculate_levels",
        "schedule": crontab(minute="*/5"),
        "options": {"queue": "trading"},
    },
    # Trading: cleanup old events daily at 3 AM
    "cleanup-events-daily": {
        "task": "api.trading.tasks.cleanup_old_events",
        "schedule": crontab(hour=3, minute=0),
        "options": {"queue": "trading"},
    },
    # Trading: start live feed for EURUSD at startup and every hour (in case of restart)
    "start-live-feed-eurusd": {
        "task": "api.trading.tasks.start_live_feed",
        "schedule": crontab(minute=1),
        "args": ["EURUSD"],
        "options": {"queue": "trading"},
    },
    # Trading: start live feed for USDJPY at startup and every hour (in case of restart)
    "start-live-feed-usdjpy": {
        "task": "api.trading.tasks.start_live_feed",
        "schedule": crontab(minute=1),
        "args": ["USDJPY"],
        "options": {"queue": "trading"},
    },
}
