from __future__ import annotations

"""Утилиты форматирования текста и чисел для Telegram-сообщений."""

import re
from datetime import datetime
from typing import Any, Mapping, Optional


def build_number_error(raw: str, *, what: str) -> str:
    """Сообщение об ошибке валидации числового ввода."""

    s = (raw or "").strip()
    if not s:
        return "Ошибка: значение пустое."
    cleaned = re.sub(r"[\s,\.]+", "", s)
    if not cleaned.isdigit():
        return (
            "Ошибка: введите целое число, можно с пробелами/запятыми/точками "
            "как разделителями тысяч."
        )
    return f"Ошибка: {what} должна быть > 0."
