from __future__ import annotations

import asyncio
import json
import ssl
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from os import getenv
from typing import TYPE_CHECKING, Any
from uuid import uuid4

from api.config.logging import get_logger
from api.trading.events.handlers import handle_candle_received
from api.trading.events.types import CandleReceived

if TYPE_CHECKING:
    import websockets

logger = get_logger(__name__)

# cTrader credentials
CTRADER_CLIENT_ID = getenv("CTRADER_CLIENT_ID", "")
CTRADER_CLIENT_SECRET = getenv("CTRADER_CLIENT_SECRET", "")
CTRADER_ACCESS_TOKEN = getenv("CTRADER_ACCESS_TOKEN", "")
CTRADER_ACCOUNT_ID = getenv("CTRADER_ACCOUNT_ID", "")
CTRADER_HOST_TYPE = getenv("CTRADER_HOST_TYPE", "demo")  # demo или live

# WebSocket endpoints
CTRADER_DEMO_HOST = "demo.ctraderapi.com"
CTRADER_LIVE_HOST = "live.ctraderapi.com"
CTRADER_PORT = 5035

# Payload types для JSON API
PAYLOAD_APP_AUTH_REQ = 2100
PAYLOAD_APP_AUTH_RES = 2101
PAYLOAD_ACCOUNT_AUTH_REQ = 2102
PAYLOAD_ACCOUNT_AUTH_RES = 2103
PAYLOAD_SYMBOLS_LIST_REQ = 2114
PAYLOAD_SYMBOLS_LIST_RES = 2115
PAYLOAD_GET_TRENDBARS_REQ = 2137
PAYLOAD_GET_TRENDBARS_RES = 2138
PAYLOAD_SUBSCRIBE_SPOTS_REQ = 2127
PAYLOAD_SUBSCRIBE_SPOTS_RES = 2128
PAYLOAD_SUBSCRIBE_LIVE_TRENDBAR_REQ = 2135
PAYLOAD_SUBSCRIBE_LIVE_TRENDBAR_RES = 2136
PAYLOAD_SPOT_EVENT = 2126
PAYLOAD_HEARTBEAT = 51

# Trendbar periods
PERIOD_M1 = 1
PERIOD_M5 = 2
PERIOD_M15 = 3
PERIOD_M30 = 4
PERIOD_H1 = 5
PERIOD_H4 = 6
PERIOD_D1 = 7


def has_ctrader_credentials() -> bool:
    """Проверить наличие cTrader credentials."""
    return bool(
        CTRADER_CLIENT_ID
        and CTRADER_CLIENT_SECRET
        and CTRADER_ACCESS_TOKEN
        and CTRADER_ACCOUNT_ID
    )


class CTraderClient:
    """Клиент для cTrader Open API через JSON WebSocket.

    Документация: https://help.ctrader.com/open-api/

    Использует JSON API через WebSocket (без внешних SDK).
    При отсутствии credentials генерируются mock данные.
    """

    def __init__(self) -> None:
        self.client_id = CTRADER_CLIENT_ID
        self.client_secret = CTRADER_CLIENT_SECRET
        self.access_token = CTRADER_ACCESS_TOKEN
        self.account_id = int(CTRADER_ACCOUNT_ID) if CTRADER_ACCOUNT_ID else 0

        # Выбор хоста
        self.host = (
            CTRADER_LIVE_HOST
            if CTRADER_HOST_TYPE.lower() == "live"
            else CTRADER_DEMO_HOST
        )
        self.port = CTRADER_PORT

        self._ws: websockets.WebSocketClientProtocol | None = None
        self._connected = False
        self._authenticated = False
        self._use_real_data = has_ctrader_credentials()
        self._symbol_ids: dict[str, int] = {}
        self._running = False
        self._msg_id = 0

    def _next_msg_id(self) -> str:
        """Генерация уникального ID сообщения."""
        self._msg_id += 1
        return f"msg_{self._msg_id}"

    async def connect(self) -> None:
        """Установить соединение с cTrader API."""
        if not self._use_real_data:
            logger.warning(
                "ctrader_no_credentials",
                message="cTrader credentials not configured, using mock data",
            )
            return

        import websockets

        uri = f"wss://{self.host}:{self.port}"
        ssl_context = ssl.create_default_context()

        logger.info("ctrader_connecting", host=self.host, port=self.port)

        try:
            self._ws = await websockets.connect(uri, ssl=ssl_context)
            self._connected = True
            logger.info("ctrader_connected")

            # Авторизация приложения
            await self._auth_application()
            # Авторизация аккаунта
            await self._auth_account()

        except Exception:
            logger.exception("ctrader_connection_failed")
            self._connected = False

    async def disconnect(self) -> None:
        """Закрыть соединение."""
        self._running = False
        if self._ws:
            await self._ws.close()
            self._ws = None
        self._connected = False
        self._authenticated = False
        logger.info("ctrader_disconnected")

    async def _send(self, payload_type: int, payload: dict) -> dict | None:
        """Отправить сообщение и получить ответ."""
        if not self._ws:
            return None

        msg = {
            "clientMsgId": self._next_msg_id(),
            "payloadType": payload_type,
            "payload": payload,
        }

        await self._ws.send(json.dumps(msg))

        # Ждём ответ
        response = await self._ws.recv()
        return json.loads(response)

    async def _auth_application(self) -> bool:
        """Авторизация приложения."""
        response = await self._send(
            PAYLOAD_APP_AUTH_REQ,
            {
                "clientId": self.client_id,
                "clientSecret": self.client_secret,
            },
        )

        if response and response.get("payloadType") == PAYLOAD_APP_AUTH_RES:
            logger.info("ctrader_app_authenticated")
            return True

        logger.error("ctrader_app_auth_failed", response=response)
        return False

    async def _auth_account(self) -> bool:
        """Авторизация аккаунта."""
        response = await self._send(
            PAYLOAD_ACCOUNT_AUTH_REQ,
            {
                "ctidTraderAccountId": self.account_id,
                "accessToken": self.access_token,
            },
        )

        if response and response.get("payloadType") == PAYLOAD_ACCOUNT_AUTH_RES:
            self._authenticated = True
            logger.info("ctrader_account_authenticated")
            return True

        logger.error("ctrader_account_auth_failed", response=response)
        return False

    async def fetch_historical_candles(
        self,
        symbol: str,
        limit: int = 50000,
        timeframe: str = "M1",
    ) -> int:
        """Получить исторические свечи.

        При наличии credentials данные загружаются автоматически
        ctrader_worker сервисом и публикуются в Redis.
        CTraderRedisConsumer слушает Redis и сохраняет данные в БД.

        Без credentials генерируются mock данные.

        Args:
            symbol: Символ валютной пары (EURUSD, USDJPY)
            limit: Количество свечей (макс 50000)
            timeframe: Таймфрейм (M1 = 1 минута)

        Returns:
            Количество полученных свечей

        """
        logger.info(
            "fetching_historical_candles",
            symbol=symbol,
            limit=limit,
            timeframe=timeframe,
            use_real_data=self._use_real_data,
        )

        if not self._use_real_data:
            return await self._generate_mock_historical_data(symbol, limit)

        # При реальных данных ctrader_worker автоматически загружает историю
        # и публикует в Redis. CTraderRedisConsumer обрабатывает и сохраняет.
        logger.info(
            "ctrader_historical_from_worker",
            symbol=symbol,
            message="Historical data is loaded by ctrader_worker service",
        )

        # Возвращаем 0 - данные придут асинхронно через Redis
        return 0

    async def _generate_mock_historical_data(
        self,
        symbol: str,
        limit: int,
    ) -> int:
        """Генерация mock данных для демонстрации."""
        from api.trading.services.candles import CandleService

        logger.info(
            "generating_mock_data",
            symbol=symbol,
            limit=limit,
        )

        base_prices = {
            "EURUSD": Decimal("1.08500"),
            "USDJPY": Decimal("149.500"),
        }
        base_price = base_prices.get(symbol.upper(), Decimal("1.00000"))

        now = datetime.utcnow()
        count = 0

        import random

        for i in range(limit):
            timestamp = now - timedelta(minutes=limit - i)

            volatility = (
                Decimal("0.0005") if symbol == "EURUSD" else Decimal("0.05")
            )
            change = Decimal(str(random.uniform(-1, 1))) * volatility

            open_price = base_price + change
            high = (
                open_price + Decimal(str(random.uniform(0, 0.5))) * volatility
            )
            low = open_price - Decimal(str(random.uniform(0, 0.5))) * volatility
            close = (
                open_price
                + Decimal(str(random.uniform(-0.3, 0.3))) * volatility
            )
            volume = random.randint(100, 5000)

            await CandleService.save_candle(
                symbol=symbol.upper(),
                timestamp=timestamp.isoformat(),
                open_price=open_price,
                high=high,
                low=low,
                close=close,
                volume=volume,
            )

            base_price = close
            count += 1

            if count % 10000 == 0:
                logger.info(
                    "mock_data_progress",
                    symbol=symbol,
                    count=count,
                    total=limit,
                )

        logger.info(
            "mock_data_generated",
            symbol=symbol,
            count=count,
        )

        return count

    async def subscribe_live(self, symbol: str) -> None:
        """Подписаться на live данные.

        При наличии credentials live данные приходят автоматически
        от ctrader_worker через Redis Pub/Sub.

        Без credentials запускается симуляция.

        Args:
            symbol: Символ валютной пары

        """
        logger.info(
            "subscribing_live",
            symbol=symbol,
            use_real_data=self._use_real_data,
        )

        if not self._use_real_data:
            await self._simulate_live_feed(symbol)
            return

        # При реальных данных ctrader_worker уже подписан на live данные
        # и публикует их в Redis. CTraderRedisConsumer обрабатывает их.
        logger.info(
            "ctrader_live_from_worker",
            symbol=symbol,
            message="Live data comes from ctrader_worker via Redis",
        )

    async def _simulate_live_feed(self, symbol: str) -> None:
        """Симуляция live feed для демонстрации."""
        import random
        from uuid import uuid4

        logger.info("starting_simulated_live_feed", symbol=symbol)

        base_prices = {
            "EURUSD": Decimal("1.08500"),
            "USDJPY": Decimal("149.500"),
        }
        base_price = base_prices.get(symbol.upper(), Decimal("1.00000"))
        correlation_id = str(uuid4())

        while True:
            volatility = (
                Decimal("0.0005") if symbol == "EURUSD" else Decimal("0.05")
            )
            change = Decimal(str(random.uniform(-1, 1))) * volatility

            open_price = base_price + change
            high = (
                open_price + Decimal(str(random.uniform(0, 0.5))) * volatility
            )
            low = open_price - Decimal(str(random.uniform(0, 0.5))) * volatility
            close = (
                open_price
                + Decimal(str(random.uniform(-0.3, 0.3))) * volatility
            )
            volume = random.randint(100, 5000)

            event = CandleReceived(
                correlation_id=correlation_id,
                symbol=symbol.upper(),
                candle_timestamp=datetime.utcnow(),
                open=open_price,
                high=high,
                low=low,
                close=close,
                volume=volume,
            )

            await handle_candle_received(event)

            base_price = close

            await asyncio.sleep(60)

    async def get_symbols(self) -> list[dict]:
        """Получить список доступных символов."""
        return [
            {"symbol": "EURUSD", "description": "Euro vs US Dollar"},
            {"symbol": "USDJPY", "description": "US Dollar vs Japanese Yen"},
        ]
