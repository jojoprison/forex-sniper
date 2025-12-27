from __future__ import annotations

import json

from channels.generic.websocket import AsyncWebsocketConsumer

from api.config.logging import get_logger
from api.trading.constants import SUPPORTED_SYMBOLS

logger = get_logger(__name__)


class TradingConsumer(AsyncWebsocketConsumer):
    """WebSocket consumer для real-time trading данных."""

    async def connect(self) -> None:
        self.symbol = self.scope["url_route"]["kwargs"]["symbol"].upper()
        self.room_group_name = f"trading_{self.symbol}"

        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name,
        )
        await self.accept()

        logger.info(
            "websocket_connected",
            symbol=self.symbol,
            channel=self.channel_name,
        )

        await self.send_snapshot()

    async def disconnect(self, close_code: int) -> None:
        await self.channel_layer.group_discard(
            self.room_group_name,
            self.channel_name,
        )
        logger.info(
            "websocket_disconnected",
            symbol=self.symbol,
            close_code=close_code,
        )

    async def receive(self, text_data: str) -> None:
        """Handle incoming messages from client."""
        try:
            data = json.loads(text_data)
            message_type = data.get("type")

            if message_type == "ping":
                await self.send(json.dumps({"type": "pong"}))

        except json.JSONDecodeError:
            await self.send(
                json.dumps({"type": "error", "message": "Invalid JSON"})
            )

    async def send_snapshot(self) -> None:
        """Send initial snapshot of candles and levels on connect."""
        from api.trading.services.candles import CandleService
        from api.trading.services.levels import LevelService

        candles = await CandleService.get_recent_candles(
            symbol=self.symbol,
            limit=100,
            compact=True,
        )
        levels = await LevelService.get_active_levels(symbol=self.symbol)

        await self.send(
            json.dumps(
                {
                    "type": "snapshot",
                    "symbol": self.symbol,
                    "candles": candles,
                    "levels": levels,
                },
            ),
        )

    async def candle_update(self, event: dict) -> None:
        """Handle candle update from channel layer."""
        data = event.get("data", {})
        await self.send(
            json.dumps(
                {
                    "type": "candle",
                    "symbol": data.get("symbol"),
                    "open": data.get("open"),
                    "high": data.get("high"),
                    "low": data.get("low"),
                    "close": data.get("close"),
                    "volume": data.get("volume"),
                    "timestamp": data.get("candle_timestamp"),
                },
            ),
        )

    async def level_update(self, event: dict) -> None:
        """Handle level update from channel layer."""
        data = event.get("data", {})
        await self.send(
            json.dumps(
                {
                    "type": "level",
                    "symbol": data.get("symbol"),
                    "level_type": data.get("level_type"),
                    "price": data.get("price"),
                    "is_active": data.get("is_active"),
                    "action": data.get("action"),
                },
            ),
        )


class MultiTradingConsumer(AsyncWebsocketConsumer):
    """WebSocket consumer для всех торговых пар одновременно."""

    async def connect(self) -> None:
        self.symbols = SUPPORTED_SYMBOLS
        self.room_group_names = [f"trading_{sym}" for sym in self.symbols]

        for group_name in self.room_group_names:
            await self.channel_layer.group_add(group_name, self.channel_name)

        await self.accept()

        logger.info(
            "websocket_multi_connected",
            symbols=list(self.symbols),
            channel=self.channel_name,
        )

        await self.send_snapshot()

    async def disconnect(self, close_code: int) -> None:
        for group_name in self.room_group_names:
            await self.channel_layer.group_discard(group_name, self.channel_name)

        logger.info(
            "websocket_multi_disconnected",
            symbols=list(self.symbols),
            close_code=close_code,
        )

    async def receive(self, text_data: str) -> None:
        """Handle incoming messages from client."""
        try:
            data = json.loads(text_data)
            message_type = data.get("type")

            if message_type == "ping":
                await self.send(json.dumps({"type": "pong"}))

        except json.JSONDecodeError:
            await self.send(
                json.dumps({"type": "error", "message": "Invalid JSON"})
            )

    async def send_snapshot(self) -> None:
        """Send initial snapshot of candles and levels for all symbols."""
        from api.trading.services.candles import CandleService
        from api.trading.services.levels import LevelService

        snapshot_data: dict[str, dict] = {}

        for symbol in self.symbols:
            candles = await CandleService.get_recent_candles(
                symbol=symbol,
                limit=100,
                compact=True,
            )
            levels = await LevelService.get_active_levels(symbol=symbol)
            snapshot_data[symbol] = {"candles": candles, "levels": levels}

        await self.send(
            json.dumps({"type": "snapshot", "data": snapshot_data}),
        )

    async def candle_update(self, event: dict) -> None:
        """Handle candle update from channel layer."""
        data = event.get("data", {})
        await self.send(
            json.dumps(
                {
                    "type": "candle",
                    "symbol": data.get("symbol"),
                    "open": data.get("open"),
                    "high": data.get("high"),
                    "low": data.get("low"),
                    "close": data.get("close"),
                    "volume": data.get("volume"),
                    "timestamp": data.get("candle_timestamp"),
                },
            ),
        )

    async def level_update(self, event: dict) -> None:
        """Handle level update from channel layer."""
        data = event.get("data", {})
        await self.send(
            json.dumps(
                {
                    "type": "level",
                    "symbol": data.get("symbol"),
                    "level_type": data.get("level_type"),
                    "price": data.get("price"),
                    "is_active": data.get("is_active"),
                    "action": data.get("action"),
                },
            ),
        )
