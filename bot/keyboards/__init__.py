from __future__ import annotations

"""
Keyboard package for Telegram bot.

Structure:
- common.py: Base components (ActionCallback, get_main_keyboard, send_message_with_keyboard)
- start.py: Start menu keyboards
"""

# Re-export for backward compatibility and convenience
from .common import (  # noqa: F401
    ActionCallback,
    back_to_menu_kb,
    get_main_keyboard,
    send_message_with_keyboard,
)
from .start import inline_start_menu_kb  # noqa: F401

__all__ = [
    # Common
    "ActionCallback",
    "back_to_menu_kb",
    "get_main_keyboard",
    "send_message_with_keyboard",
    # Start
    "inline_start_menu_kb",
    # Lead
    "lead_after_calc_kb",
    "lead_back_to_menu_kb",
]
