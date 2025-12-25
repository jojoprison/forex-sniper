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
        self._listen_task: asyncio.Task | None = None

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
            if not await self._auth_application():
                await self.disconnect()
                msg = "cTrader app authentication failed"
                raise RuntimeError(msg)
            # Авторизация аккаунта
            if not await self._auth_account():
                await self.disconnect()
                msg = "cTrader account authentication failed"
                raise RuntimeError(msg)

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

    async def _get_symbol_id(self, symbol: str) -> int | None:
        """Получить ID символа по имени."""
        if symbol in self._symbol_ids:
            return self._symbol_ids[symbol]

        # Запрашиваем список символов
        response = await self._send(
            PAYLOAD_SYMBOLS_LIST_REQ,
            {
                "ctidTraderAccountId": self.account_id,
                "includeArchivedSymbols": False,
            },
        )

        if (
            not response
            or response.get("payloadType") != PAYLOAD_SYMBOLS_LIST_RES
        ):
            logger.error("ctrader_symbols_list_failed", response=response)
            return None

        # Ищем нужный символ
        symbols = response.get("payload", {}).get("symbol", [])
        for sym in symbols:
            if sym.get("symbolName") == symbol:
                self._symbol_ids[symbol] = sym.get("symbolId")
                return self._symbol_ids[symbol]

        logger.warning("ctrader_symbol_not_found", symbol=symbol)
        return None

    def _transform_trendbar(
        self,
        trendbar: dict,
        symbol: str,
    ) -> dict[str, Any]:
        """Преобразовать trendbar в формат свечи."""
        # Время в минутах UTC → datetime
        timestamp_minutes = trendbar.get("utcTimestampInMinutes", 0)
        open_time = datetime.fromtimestamp(timestamp_minutes * 60, tz=UTC)

        # Цены хранятся в относительном формате
        low = trendbar.get("low", 0)
        delta_open = trendbar.get("deltaOpen", 0)
        delta_high = trendbar.get("deltaHigh", 0)
        delta_close = trendbar.get("deltaClose", 0)

        low_price = Decimal(str(low)) / Decimal("100000")
        open_price = Decimal(str(low + delta_open)) / Decimal("100000")
        high_price = Decimal(str(low + delta_high)) / Decimal("100000")
        close_price = Decimal(str(low + delta_close)) / Decimal("100000")

        return {
            "symbol": symbol,
            "timestamp": open_time,
            "open": open_price,
            "high": high_price,
            "low": low_price,
            "close": close_price,
            "volume": trendbar.get("volume", 0),
        }

    async def fetch_historical_candles(
        self,
        symbol: str,
        limit: int = 50000,
        timeframe: str = "M1",
    ) -> int:
        """Получить исторические свечи.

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

        # Реальные данные через JSON WebSocket
        if not self._authenticated:
            await self.connect()

        symbol_id = await self._get_symbol_id(symbol)
        if not symbol_id:
            logger.error("ctrader_symbol_id_not_found", symbol=symbol)
            return 0

        # cTrader ограничивает M1 данные 21 днями за запрос
        # Для 50000 свечей нужно ~35 дней, делаем несколько запросов
        from api.trading.services.candles import CandleService

        total_count = 0
        now = datetime.now(tz=UTC)
        max_days_per_request = 21
        minutes_per_day = 24 * 60  # 1440 минут

        # Вычисляем сколько дней нужно для limit свечей
        total_days_needed = (limit // minutes_per_day) + 1
        chunks = (total_days_needed // max_days_per_request) + 1

        logger.info(
            "ctrader_historical_loading",
            symbol=symbol,
            limit=limit,
            chunks=chunks,
        )

        for chunk in range(chunks):
            if total_count >= limit:
                break

            # Вычисляем временной диапазон для этого чанка
            to_time = now - timedelta(days=chunk * max_days_per_request)
            from_time = to_time - timedelta(days=max_days_per_request)

            response = await self._send(
                PAYLOAD_GET_TRENDBARS_REQ,
                {
                    "ctidTraderAccountId": self.account_id,
                    "symbolId": symbol_id,
                    "period": PERIOD_M1,
                    "fromTimestamp": int(from_time.timestamp() * 1000),
                    "toTimestamp": int(to_time.timestamp() * 1000),
                },
            )

            if (
                not response
                or response.get("payloadType") != PAYLOAD_GET_TRENDBARS_RES
            ):
                logger.error(
                    "ctrader_trendbars_failed",
                    response=response,
                    chunk=chunk,
                )
                continue

            trendbars = response.get("payload", {}).get("trendbar", [])

            for trendbar in trendbars:
                if total_count >= limit:
                    break

                candle = self._transform_trendbar(trendbar, symbol)
                await CandleService.save_candle(
                    symbol=candle["symbol"],
                    timestamp=candle["timestamp"].isoformat(),
                    open_price=candle["open"],
                    high=candle["high"],
                    low=candle["low"],
                    close=candle["close"],
                    volume=candle["volume"],
                )
                total_count += 1

            logger.info(
                "ctrader_historical_chunk_loaded",
                symbol=symbol,
                chunk=chunk + 1,
                chunks=chunks,
                count=len(trendbars),
                total=total_count,
            )

        logger.info(
            "ctrader_historical_loaded",
            symbol=symbol,
            count=total_count,
        )

        return total_count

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

        now = datetime.now(tz=UTC)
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

        # Реальные данные через JSON WebSocket
        if not self._authenticated:
            await self.connect()

        symbol_id = await self._get_symbol_id(symbol)
        if not symbol_id:
            logger.error("ctrader_symbol_id_not_found", symbol=symbol)
            return

        # Сначала подписываемся на spots (обязательно перед trendbars)
        spots_response = await self._send(
            PAYLOAD_SUBSCRIBE_SPOTS_REQ,
            {
                "ctidTraderAccountId": self.account_id,
                "symbolId": [symbol_id],
                "subscribeToSpotTimestamp": True,
            },
        )

        if (
            not spots_response
            or spots_response.get("payloadType") != PAYLOAD_SUBSCRIBE_SPOTS_RES
        ):
            logger.error(
                "ctrader_spots_subscribe_failed", response=spots_response
            )
            return

        logger.info("ctrader_spots_subscribed", symbol=symbol)

        # Подписываемся на live trendbars
        trendbar_response = await self._send(
            PAYLOAD_SUBSCRIBE_LIVE_TRENDBAR_REQ,
            {
                "ctidTraderAccountId": self.account_id,
                "symbolId": symbol_id,
                "period": PERIOD_M1,
            },
        )

        if (
            not trendbar_response
            or trendbar_response.get("payloadType")
            != PAYLOAD_SUBSCRIBE_LIVE_TRENDBAR_RES
        ):
            logger.error(
                "ctrader_trendbar_subscribe_failed", response=trendbar_response
            )
            return

        logger.info("ctrader_live_subscribed", symbol=symbol)

        # Запускаем слушатель live событий
        self._running = True
        await self._listen_live_events(symbol)

    async def _listen_live_events(self, symbol: str) -> None:
        """Слушать live события от cTrader."""
        correlation_id = str(uuid4())

        logger.info("ctrader_listening_live", symbol=symbol)

        try:
            while self._running and self._ws:
                try:
                    raw_message = await asyncio.wait_for(
                        self._ws.recv(),
                        timeout=30.0,
                    )
                    message = json.loads(raw_message)
                    payload_type = message.get("payloadType")

                    # Пропускаем heartbeat
                    if payload_type == PAYLOAD_HEARTBEAT:
                        continue

                    # Обрабатываем spot events (содержат закрытые свечи)
                    if payload_type == PAYLOAD_SPOT_EVENT:
                        payload = message.get("payload", {})
                        trendbars = payload.get("trendbar", [])

                        for trendbar in trendbars:
                            candle = self._transform_trendbar(trendbar, symbol)

                            event = CandleReceived(
                                correlation_id=correlation_id,
                                symbol=symbol.upper(),
                                candle_timestamp=candle["timestamp"],
                                open=candle["open"],
                                high=candle["high"],
                                low=candle["low"],
                                close=candle["close"],
                                volume=candle["volume"],
                            )

                            await handle_candle_received(event)

                            logger.debug(
                                "ctrader_live_candle",
                                symbol=symbol,
                                timestamp=str(candle["timestamp"]),
                                close=str(candle["close"]),
                            )

                except TimeoutError:
                    # Таймаут - отправляем heartbeat для поддержания соединения
                    continue

        except Exception:
            logger.exception("ctrader_live_listener_error")
        finally:
            logger.info("ctrader_live_listener_stopped", symbol=symbol)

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
                candle_timestamp=datetime.now(tz=UTC),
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
