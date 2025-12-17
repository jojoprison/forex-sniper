from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from aiogram import F, Router
from aiogram.filters import Command

from bot.keyboards import ActionCallback, send_message_with_keyboard
from bot.keyboards.start import inline_start_menu_kb
from bot.utils.fsm import reset_wizard
from bot.utils.user import ensure_user

if TYPE_CHECKING:
    from aiogram.fsm.context import FSMContext
    from aiogram.types import Message

router = Router()
logger = logging.getLogger(__name__)


@router.message(Command(commands=["start"]))
async def handle_start_command(message: Message, state: FSMContext) -> None:
    if message.from_user is None:
        return

    if getattr(message.from_user, "is_bot", False):
        # Не регистрируем ботов как пользователей.
        return

    # Сброс состояния визарда при входе в /start
    await reset_wizard(state)

    tg = message.from_user
    username = tg.username or ""
    first_name = tg.first_name or ""
    last_name = tg.last_name or ""

    logger.info("/start tg_id=%s username=%s", tg.id, username)

    # Ищем или создаём юзера по telegram_id (username не уникален)
    await ensure_user(tg)

    await message.answer(
        "Выберите действие ниже:",
        reply_markup=inline_start_menu_kb(),
    )


@router.message(Command(commands=["id"]))
async def handle_id_command(message: Message) -> None:
    """Показать ID пользователя и чата."""
    if message.from_user is None:
        return
    await send_message_with_keyboard(
        message,
        f"User Id: <b>{message.from_user.id}</b>\nChat Id: <b>{message.chat.id}</b>",
    )


@router.callback_query(ActionCallback.filter(F.action == "start"))
async def process_start_callback(
    callback,
    callback_data: ActionCallback,
) -> None:
    """Обработка fallback кнопки Menu."""
    await callback.answer()
    if callback.message:
        await callback.message.edit_text(
            "Выберите действие:",
            reply_markup=inline_start_menu_kb(),
        )
