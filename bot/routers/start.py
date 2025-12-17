from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from aiogram import Router
from aiogram.filters import Command

if TYPE_CHECKING:
    from aiogram.types import Message

router = Router()
logger = logging.getLogger(__name__)

WELCOME_MESSAGE = """
<b>Forex Sniper - Notification Bot</b>

This bot sends admin notifications about system events.

<b>How to get notifications:</b>

1. Get your Telegram ID with /id command
2. Add it to <code>.env</code> file:

<code>TELEGRAM_ADMIN_IDS=YOUR_ID</code>

For multiple admins, separate IDs with comma:

<code>TELEGRAM_ADMIN_IDS=123,456,789</code>

3. Restart the project: <code>make upb</code>
""".strip()


@router.message(Command(commands=["start"]))
async def handle_start_command(message: Message) -> None:
    """Show welcome message with instructions."""
    if message.from_user is None:
        return

    logger.info("/start tg_id=%s", message.from_user.id)

    await message.answer(WELCOME_MESSAGE, parse_mode="HTML")


@router.message(Command(commands=["id"]))
async def handle_id_command(message: Message) -> None:
    """Show user and chat ID."""
    if message.from_user is None:
        return

    text = (
        f"<b>Your Telegram ID:</b> <code>{message.from_user.id}</code>\n\n"
        f"Add this to your <code>.env</code>:\n"
        f"<code>TELEGRAM_ADMIN_IDS={message.from_user.id}</code>"
    )
    await message.answer(text, parse_mode="HTML")
