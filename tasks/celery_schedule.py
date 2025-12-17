"""Celery periodic tasks schedule.

This module holds Celery Beat schedule. Keep only scheduling concerns here,
so that tasks remain in their own modules under the relevant apps.

How to extend:
- Add a new entry to `beat_schedule` below.
- Use `crontab(...)` for calendar-based schedules, or `schedule(seconds)` for intervals.
- Optionally set `options={"queue": "<queue-name>"}` to route to a non-default queue.
"""
from __future__ import annotations

from celery.schedules import crontab, schedule
from datetime import timedelta

beat_schedule: dict[str, dict] = {
    # Every 10 minutes: sync LLM config cache
    "sync-llm-config-every-10-min": {
        "task": "api.ai.tasks.sync_llm_config_with_cache",
        "schedule": crontab(minute="*/10"),
        # "options": {"queue": "ai"},  # uncomment to route to a specific queue
    },
    # Example of fixed-interval schedule (every 5 minutes)
    # Отключено, так как примерная таска api.core.tasks.example_interval
    # не реализована и вызывает ошибки у воркера.
    # "example-interval-task": {
    #     "task": "api.core.tasks.example_interval",
    #     "schedule": schedule(run_every=timedelta(minutes=5)),
    # },
}
