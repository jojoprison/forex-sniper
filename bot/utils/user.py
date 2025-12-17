from __future__ import annotations

import logging

from api.user.models import User


logger = logging.getLogger(__name__)


async def ensure_user(tg_user):
    """
    Возвращает или создаёт пользователя по Telegram user.

    Безопасно возвращает None, если tg_user не передан.
    """
    if tg_user is None:
        return None

    if getattr(tg_user, "is_bot", False):
        logger.warning(
            "ensure_user: user is flagged as bot by Telegram; "
            "user_id=%s username=%s first_name=%s is_premium=%s language=%s",
            getattr(tg_user, "id", None),
            getattr(tg_user, "username", None),
            getattr(tg_user, "first_name", None),
            getattr(tg_user, "is_premium", None),
            getattr(tg_user, "language_code", None),
        )
        return None

    user, _ = await User.objects.aupdate_or_create(
        telegram_id=tg_user.id,
        defaults={
            "username": tg_user.username or "",
            "first_name": tg_user.first_name or "",
            "last_name": tg_user.last_name or "",
        },
    )
    return user
