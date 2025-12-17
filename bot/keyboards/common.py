from __future__ import annotations

import os
from typing import TYPE_CHECKING

from aiogram.filters.callback_data import CallbackData
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    WebAppInfo,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder

if TYPE_CHECKING:
    from aiogram.types import CallbackQuery, Message


# =============================================================================
# Callback Data
# =============================================================================
class ActionCallback(CallbackData, prefix="action"):
    """Generic action callback for simple navigation."""

    action: str


# =============================================================================
# Constants
# =============================================================================
BTN_BACK_TO_MENU = "🏠 В главное меню"
CALLBACK_BACK_TO_MENU = "lead:back_to_menu"


# =============================================================================
# Base Keyboards
# =============================================================================
def get_main_keyboard() -> InlineKeyboardMarkup:
    """Main keyboard with webapp or fallback menu button."""
    builder = InlineKeyboardBuilder()
    webapp_url = os.getenv("TELEGRAM_WEBAPP_URL", "").strip()

    if webapp_url:
        builder.row(
            InlineKeyboardButton(
                text="Catalog",
                web_app=WebAppInfo(url=webapp_url),
            ),
        )
    else:
        builder.row(
            InlineKeyboardButton(
                text="Menu",
                callback_data=ActionCallback(action="start").pack(),
            ),
        )
    return builder.as_markup()


def back_to_menu_kb() -> InlineKeyboardMarkup:
    """Single-button keyboard to return to main menu."""
    builder = InlineKeyboardBuilder()
    builder.button(text=BTN_BACK_TO_MENU, callback_data=CALLBACK_BACK_TO_MENU)
    return builder.as_markup()


# =============================================================================
# Message Helpers
# =============================================================================
async def send_message_with_keyboard(
    message_or_callback: Message | CallbackQuery,
    text: str,
    **kwargs,
) -> Message:
    """Send/edit message with default main keyboard.

    Automatically uses get_main_keyboard() if no reply_markup provided.
    Handles both Message and CallbackQuery objects.
    """
    from aiogram.types import CallbackQuery, Message

    if "reply_markup" not in kwargs:
        kwargs["reply_markup"] = get_main_keyboard()

    if isinstance(message_or_callback, Message):
        return await message_or_callback.answer(text, **kwargs)

    if (
        isinstance(message_or_callback, CallbackQuery)
        and message_or_callback.message
    ):
        return await message_or_callback.message.edit_text(text, **kwargs)

    msg = "Unsupported object type for sending message"
    raise ValueError(msg)
