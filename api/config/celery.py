from __future__ import annotations

from os import getenv

from kombu import Exchange, Queue

from api.config.application import TIME_ZONE

broker_url = getenv("CELERY_BROKER_URL", "redis://localhost:6379/0")
result_backend = getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/0")

task_serializer = "json"
result_serializer = "json"
accept_content = ["json"]

task_always_eager = (
    getenv("CELERY_TASK_ALWAYS_EAGER", "false").lower() == "true"
)
task_eager_propagates = (
    getenv("CELERY_TASK_EAGER_PROPAGATES", "false").lower() == "true"
)
task_ignore_result = (
    getenv("CELERY_TASK_IGNORE_RESULT", "false").lower() == "true"
)

timezone = TIME_ZONE
enable_utc = True

# Optional: declare default exchange/queue to make routing explicit
# These defaults are used if task doesn't specify options and no route matches
task_default_exchange = "default"
task_default_exchange_type = "direct"
task_default_routing_key = "default"
task_default_queue = "default"

# Optional: declarative queues for project (extend as needed)
# These allow routing by queue name and routing_key
task_queues = (
    Queue("default", Exchange("default"), routing_key="default"),
    Queue("ai", Exchange("ai"), routing_key="ai"),
    Queue("trading", Exchange("trading"), routing_key="trading"),
)

# Optional: task routing rules (module or task name patterns)
# Use ** for nested modules (api.trading.tasks.*)
task_routes = {
    "api.ai.tasks.*": {"queue": "ai", "routing_key": "ai"},
    "api.trading.tasks.*": {"queue": "trading", "routing_key": "trading"},
}

# Centralized beat schedule import (optional file)
try:  # tasks/celery_schedule.py may be absent in some projects
    from tasks.celery_schedule import (
        beat_schedule,  # type: ignore
    )
except Exception:
    beat_schedule = {}
