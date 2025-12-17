from __future__ import annotations

"""Уведомления для админов (шаблон из calc-проекта).

Содержит хелперы, которые можно вызывать из обработчиков при появлении
заявок или ошибок. Сейчас не привязан к конкретным моделям, но ожидает,
что объект lead имеет поля id, name, phone, created_at, user, calculation_data.
"""

import logging
from typing import TYPE_CHECKING

from bot.utils.admin import get_admin_ids

if TYPE_CHECKING:  # pragma: no cover - type-only imports
    from aiogram import Bot
    from api.user.models import Lead

logger = logging.getLogger(__name__)


async def notify_admins_about_error(
    bot: "Bot",
    error_message: str,
    user_id: int | None = None,
) -> None:
    """Отправить уведомление админам об ошибке в боте."""

    admin_ids = get_admin_ids()
    if not admin_ids:
        return

    from datetime import datetime

    message = (
        "⚠️ <b>Ошибка в боте</b>\n\n"
        f"📝 <b>Описание:</b> {error_message}\n"
    )

    if user_id is not None:
        message += f"👤 <b>Пользователь:</b> {user_id}\n"

    message += f"🕐 <b>Время:</b> {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"

    for admin_id in admin_ids:
        try:
            await bot.send_message(
                chat_id=admin_id,
                text=message,
                parse_mode="HTML",
            )
        except Exception as exc:  # noqa: BLE001
            logger.error(
                "Ошибка отправки уведомления об ошибке админу %s: %s",
                admin_id,
                exc,
            )
