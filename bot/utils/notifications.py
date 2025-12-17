"""Уведомления для админов (шаблон из calc-проекта).

Содержит хелперы, которые можно вызывать из обработчиков при появлении
заявок или ошибок. Сейчас не привязан к конкретным моделям, но ожидает,
что объект lead имеет поля id, name, phone, created_at, user, calculation_data.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from bot.config.bot import TELEGRAM_BOT_TOKEN
from bot.utils.admin import get_admin_ids

logger = logging.getLogger(__name__)

_background_tasks: set[asyncio.Task[None]] = set()


def _get_standalone_bot() -> Bot:
    """Создать standalone экземпляр бота для отправки уведомлений из Django."""
    return Bot(
        TELEGRAM_BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )


async def notify_admins(
    message: str,
    bot: Bot | None = None,
) -> None:
    """Send notification to all admins.

    Args:
        message: Message text (supports HTML).
        bot: Bot instance. If not provided, standalone bot is created.

    """
    admin_ids = get_admin_ids()
    if not admin_ids:
        logger.warning(
            "notify_admins: TELEGRAM_ADMIN_IDS не задан, уведомление не отправлено"
        )
        return

    standalone = bot is None
    if standalone:
        bot = _get_standalone_bot()

    assert bot is not None  # for mypy  # noqa: S101
    try:
        for admin_id in admin_ids:
            try:
                await bot.send_message(chat_id=admin_id, text=message)
            except Exception:
                logger.exception(
                    "Failed to send notification to admin %s", admin_id
                )
    finally:
        if standalone:
            await bot.session.close()


def notify_admins_sync(message: str) -> None:
    """Sync wrapper for notify_admins (for Django views/commands)."""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None

    if loop is not None:
        # Already in async context - create task and track it
        task = asyncio.create_task(notify_admins(message))
        _background_tasks.add(task)
        task.add_done_callback(_background_tasks.discard)
    else:
        # Sync context - run new event loop
        asyncio.run(notify_admins(message))


async def notify_admins_about_error(
    bot: Bot,
    error_message: str,
    user_id: int | None = None,
) -> None:
    """Send error notification to admins."""
    admin_ids = get_admin_ids()
    if not admin_ids:
        return

    now = datetime.now(tz=UTC)
    msg = f"\u26a0\ufe0f <b>Bot error</b>\n\n\ud83d\udcdd <b>Description:</b> {error_message}\n"

    if user_id is not None:
        msg += f"\ud83d\udc64 <b>User:</b> {user_id}\n"

    msg += f"\ud83d\udd50 <b>Time:</b> {now.strftime('%d.%m.%Y %H:%M:%S')} UTC"

    for admin_id in admin_ids:
        try:
            await bot.send_message(
                chat_id=admin_id,
                text=msg,
                parse_mode="HTML",
            )
        except Exception:
            logger.exception(
                "Failed to send error notification to admin %s", admin_id
            )
