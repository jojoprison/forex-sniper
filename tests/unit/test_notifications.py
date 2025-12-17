"""Tests for bot/utils/notifications.py."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from bot.utils.notifications import (
    _get_standalone_bot,
    notify_admins,
    notify_admins_sync,
)


class TestGetStandaloneBot:
    """Tests for _get_standalone_bot function."""

    @patch(
        "bot.utils.notifications.TELEGRAM_BOT_TOKEN",
        "123456789:ABCdefGHIjklMNOpqrsTUVwxyz",
    )
    def test_creates_bot_with_token(self) -> None:
        """Bot is created with correct token."""
        test_token = "123456789:ABCdefGHIjklMNOpqrsTUVwxyz"  # noqa: S105
        bot = _get_standalone_bot()
        assert bot.token == test_token


class TestNotifyAdmins:
    """Tests for notify_admins async function."""

    @pytest.mark.asyncio
    @patch("bot.utils.notifications.get_admin_ids", return_value=[])
    async def test_no_admins_logs_warning(
        self,
        _mock_get_admin_ids: MagicMock,  # noqa: PT019
    ) -> None:
        """When no admin IDs configured, warning is logged."""
        with patch("bot.utils.notifications.logger") as mock_logger:
            await notify_admins("test message")
            mock_logger.warning.assert_called_once()

    @pytest.mark.asyncio
    @patch("bot.utils.notifications.get_admin_ids", return_value=[123, 456])
    @patch("bot.utils.notifications._get_standalone_bot")
    async def test_sends_to_all_admins(
        self,
        mock_get_bot: MagicMock,
        _mock_get_admin_ids: MagicMock,  # noqa: PT019
    ) -> None:
        """Message is sent to all admin IDs."""
        mock_bot = AsyncMock()
        mock_bot.send_message = AsyncMock()
        mock_bot.session.close = AsyncMock()
        mock_get_bot.return_value = mock_bot

        await notify_admins("test message")

        expected_call_count = 2
        assert mock_bot.send_message.call_count == expected_call_count
        mock_bot.send_message.assert_any_call(chat_id=123, text="test message")
        mock_bot.send_message.assert_any_call(chat_id=456, text="test message")
        mock_bot.session.close.assert_called_once()

    @pytest.mark.asyncio
    @patch("bot.utils.notifications.get_admin_ids", return_value=[123])
    async def test_uses_provided_bot(
        self,
        _mock_get_admin_ids: MagicMock,  # noqa: PT019
    ) -> None:
        """When bot is provided, uses it instead of creating standalone."""
        mock_bot = AsyncMock()
        mock_bot.send_message = AsyncMock()

        await notify_admins("test message", bot=mock_bot)

        mock_bot.send_message.assert_called_once_with(
            chat_id=123, text="test message"
        )


class TestNotifyAdminsSync:
    """Tests for notify_admins_sync function."""

    @patch(
        "bot.utils.notifications.asyncio.get_running_loop",
        side_effect=RuntimeError,
    )
    @patch("bot.utils.notifications.asyncio.run")
    def test_sync_context_uses_asyncio_run(
        self,
        mock_run: MagicMock,
        _mock_get_loop: MagicMock,  # noqa: PT019
    ) -> None:
        """In sync context, asyncio.run is used."""
        notify_admins_sync("test message")
        mock_run.assert_called_once()
