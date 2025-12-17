from __future__ import annotations

import hashlib
import hmac
import time
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping


def validate_data_hash(
    data: Mapping[str, str],
    bot_token: str,
    *,
    max_age: int = 60 * 60 * 24,
) -> bool:
    """Проверка хеша данных Telegram Login Widget.

    См. официальную документацию Telegram по аутентификации через виджет:
    https://core.telegram.org/widgets/login
    """
    if not bot_token:
        return False

    received_hash = data.get("hash")
    if not received_hash:
        return False

    try:
        auth_date = int(data.get("auth_date", "0"))
    except (TypeError, ValueError):
        return False

    if time.time() - auth_date > max_age:
        return False

    auth_data = {k: v for k, v in data.items() if k != "hash"}
    data_check_string = "\n".join(
        f"{k}={auth_data[k]}" for k in sorted(auth_data)
    )

    secret_key = hashlib.sha256(bot_token.encode()).digest()
    computed_hash = hmac.new(
        secret_key,
        data_check_string.encode(),
        hashlib.sha256,
    ).hexdigest()

    return hmac.compare_digest(computed_hash, received_hash)
