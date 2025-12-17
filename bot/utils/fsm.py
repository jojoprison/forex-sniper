from __future__ import annotations

"""FSM-хелперы для бота."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from aiogram.fsm.context import FSMContext


async def reset_wizard(state: FSMContext) -> None:
    """Сбросить состояние и данные FSM-«визарда».

    Унифицированный помощник для любых многошаговых форм.
    """
    await state.clear()
