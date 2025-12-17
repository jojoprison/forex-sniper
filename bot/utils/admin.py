from __future__ import annotations

"""Утилиты для работы с администраторами бота.

Читают список ID админов из переменной окружения TELEGRAM_ADMIN_IDS.
"""

import os


def get_admin_ids() -> list[int]:
    """Получить список ID админов из TELEGRAM_ADMIN_IDS.

    Формат переменной: "123,456,789".
    Невалидные значения (не цифры) игнорируются.
    """

    admin_ids_str = os.getenv("TELEGRAM_ADMIN_IDS", "")
    if not admin_ids_str.strip():
        return []

    admin_ids: list[int] = []
    for raw in admin_ids_str.split(","):
        raw = raw.strip()
        if raw.isdigit():
            admin_ids.append(int(raw))

    return admin_ids


def is_admin(user_id: int) -> bool:
    """Проверить, является ли пользователь админом."""

    return user_id in get_admin_ids()
