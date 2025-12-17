from __future__ import annotations

"""Маршрутизаторы бота."""

from aiogram import Router

from bot.routers.creator_studio import router as creator_studio_router
from bot.routers.start import router as start_router

router = Router()
router.include_router(start_router)
router.include_router(creator_studio_router)
