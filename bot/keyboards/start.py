from __future__ import annotations

from typing import TYPE_CHECKING

from aiogram.utils.keyboard import InlineKeyboardBuilder

if TYPE_CHECKING:
    from aiogram.types import InlineKeyboardMarkup

# =============================================================================
# Start Menu Buttons
# =============================================================================
START_MENU_BUTTONS: list[tuple[str, str]] = [
    ("Убрать фон на фото", "start:remove_bg"),
    # ("Примерка образа", "start:outfit_tryon"),  # TODO: включить позже
]


def inline_start_menu_kb() -> InlineKeyboardMarkup:
    """Main start menu keyboard with all available actions."""
    builder = InlineKeyboardBuilder()
    for text, callback_data in START_MENU_BUTTONS:
        builder.button(text=text, callback_data=callback_data)
    builder.adjust(1)
    return builder.as_markup()
