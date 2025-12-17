#!/usr/bin/env python3
"""Точка входа для cTrader Worker.

Запускает worker для получения данных из cTrader Open API
и публикации их в Redis для основного приложения.
"""

from __future__ import annotations

import signal
import sys

import structlog

from ctrader_worker.client import CTraderWorker
from ctrader_worker.config import (
    CTRADER_ACCESS_TOKEN,
    CTRADER_ACCOUNT_ID,
    CTRADER_CLIENT_ID,
    CTRADER_CLIENT_SECRET,
)

# Настройка логирования
structlog.configure(
    processors=[
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.JSONRenderer(),
    ],
    wrapper_class=structlog.stdlib.BoundLogger,
    context_class=dict,
    logger_factory=structlog.PrintLoggerFactory(),
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger(__name__)


def check_credentials() -> bool:
    """Проверить наличие credentials."""
    if not all(
        [
            CTRADER_CLIENT_ID,
            CTRADER_CLIENT_SECRET,
            CTRADER_ACCESS_TOKEN,
            CTRADER_ACCOUNT_ID,
        ]
    ):
        logger.warning(
            "ctrader_credentials_missing",
            message="cTrader credentials not configured. "
            "Set CTRADER_CLIENT_ID, CTRADER_CLIENT_SECRET, "
            "CTRADER_ACCESS_TOKEN, CTRADER_ACCOUNT_ID in .env",
        )
        return False
    return True


def main() -> int:
    """Главная функция."""
    logger.info("ctrader_worker_starting")

    if not check_credentials():
        logger.info(
            "ctrader_worker_idle",
            message="Running in idle mode - no credentials provided",
        )
        # В режиме без credentials просто держим процесс живым
        # Это позволяет контейнеру не падать в docker-compose
        import time

        while True:
            time.sleep(60)
            logger.debug("ctrader_worker_idle_tick")

    worker = CTraderWorker()

    # Обработка сигналов для graceful shutdown
    def signal_handler(signum: int, frame: object) -> None:
        logger.info("ctrader_worker_signal", signal=signum)
        worker.stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    try:
        worker.start()
    except KeyboardInterrupt:
        logger.info("ctrader_worker_interrupted")
        worker.stop()
    except Exception:
        logger.exception("ctrader_worker_error")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
