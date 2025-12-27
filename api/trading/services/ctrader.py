from __future__ import annotations

import asyncio
import calendar
import threading
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from os import getenv
from typing import Any
from uuid import uuid4

from api.config.logging import get_logger
from api.trading.constants import BASE_PRICES
from api.trading.events.handlers import handle_candle_received
from api.trading.events.types import CandleReceived

logger = get_logger(__name__)

# cTrader credentials
CTRADER_CLIENT_ID = getenv("CTRADER_CLIENT_ID", "")
CTRADER_CLIENT_SECRET = getenv("CTRADER_CLIENT_SECRET", "")
CTRADER_ACCESS_TOKEN = getenv("CTRADER_ACCESS_TOKEN", "")
CTRADER_ACCOUNT_ID = getenv("CTRADER_ACCOUNT_ID", "")
CTRADER_HOST_TYPE = getenv("CTRADER_HOST_TYPE", "demo")  # demo или live


def has_ctrader_credentials() -> bool:
    """Проверить наличие cTrader credentials."""
    return bool(
        CTRADER_CLIENT_ID
        and CTRADER_CLIENT_SECRET
        and CTRADER_ACCESS_TOKEN
        and CTRADER_ACCOUNT_ID
    )


class CTraderClient:
    """Клиент для cTrader Open API через Protobuf.

    Документация: https://help.ctrader.com/open-api/

    Использует официальную библиотеку ctrader_open_api с Protobuf.
    При отсутствии credentials генерируются mock данные.
    """

    def __init__(self) -> None:
        self.client_id = CTRADER_CLIENT_ID
        self.client_secret = CTRADER_CLIENT_SECRET
        self.access_token = CTRADER_ACCESS_TOKEN
        self.account_id = int(CTRADER_ACCOUNT_ID) if CTRADER_ACCOUNT_ID else 0
        self.host_type = CTRADER_HOST_TYPE.lower()

        self._use_real_data = has_ctrader_credentials()
        self._symbol_ids: dict[str, int] = {}
        self._client: Any = None
        self._authenticated = False
        self._running = False

        # Результаты для синхронных вызовов
        self._result: Any = None
        self._error: Exception | None = None
        self._event = threading.Event()

    def _get_host(self) -> str:
        """Получить хост для подключения."""
        from ctrader_open_api import EndPoints

        if self.host_type == "live":
            return EndPoints.PROTOBUF_LIVE_HOST
        return EndPoints.PROTOBUF_DEMO_HOST

    def _transform_trendbar(self, trendbar: Any, symbol: str) -> dict[str, Any]:
        """Преобразовать trendbar в формат свечи."""
        open_time = datetime.fromtimestamp(
            trendbar.utcTimestampInMinutes * 60, tz=UTC
        )

        low_price = Decimal(str(trendbar.low)) / Decimal("100000")
        open_price = (
            Decimal(str(trendbar.low + trendbar.deltaOpen)) / Decimal("100000")
        )
        high_price = (
            Decimal(str(trendbar.low + trendbar.deltaHigh)) / Decimal("100000")
        )
        close_price = (
            Decimal(str(trendbar.low + trendbar.deltaClose)) / Decimal("100000")
        )

        return {
            "symbol": symbol,
            "timestamp": open_time,
            "open": open_price,
            "high": high_price,
            "low": low_price,
            "close": close_price,
            "volume": trendbar.volume,
        }

    def _run_twisted_client(
        self,
        symbol: str,
        operation: str,
        weeks: int = 50,
    ) -> None:
        """Запустить Twisted клиент в отдельном потоке."""
        from ctrader_open_api import Client, EndPoints, Protobuf, TcpProtocol
        from ctrader_open_api.messages.OpenApiMessages_pb2 import (
            ProtoOAApplicationAuthReq,
            ProtoOAAccountAuthReq,
            ProtoOASymbolsListReq,
            ProtoOAGetTrendbarsReq,
        )
        from ctrader_open_api.messages.OpenApiModelMessages_pb2 import (
            ProtoOATrendbarPeriod,
        )
        from twisted.internet import reactor

        self._result = None
        self._error = None
        trendbars_data: list = []
        symbol_id: int | None = None

        host = self._get_host()
        client = Client(host, EndPoints.PROTOBUF_PORT, TcpProtocol)

        def on_error(failure: Any) -> None:
            logger.error("ctrader_error", error=str(failure))
            self._error = Exception(str(failure))
            if reactor.running:
                reactor.stop()

        def on_trendbars_response(result: Any) -> None:
            nonlocal trendbars_data
            data = Protobuf.extract(result)
            trendbars_data.extend(list(data.trendbar))
            logger.info(
                "ctrader_trendbars_received",
                count=len(data.trendbar),
                total=len(trendbars_data),
            )
            self._result = trendbars_data
            if reactor.running:
                reactor.stop()

        def on_symbols_response(result: Any) -> None:
            nonlocal symbol_id
            data = Protobuf.extract(result)
            for sym in data.symbol:
                if sym.symbolName == symbol:
                    symbol_id = sym.symbolId
                    self._symbol_ids[symbol] = symbol_id
                    break

            if not symbol_id:
                self._error = Exception(f"Symbol {symbol} not found")
                if reactor.running:
                    reactor.stop()
                return

            logger.info("ctrader_symbol_found", symbol=symbol, symbol_id=symbol_id)

            # Запрашиваем trendbars
            request = ProtoOAGetTrendbarsReq()
            request.symbolId = symbol_id
            request.ctidTraderAccountId = self.account_id
            request.period = ProtoOATrendbarPeriod.M1
            request.fromTimestamp = int(
                calendar.timegm(
                    (datetime.utcnow() - timedelta(weeks=weeks)).utctimetuple()
                )
            ) * 1000
            request.toTimestamp = int(
                calendar.timegm(datetime.utcnow().utctimetuple())
            ) * 1000
            deferred = client.send(request)
            deferred.addCallbacks(on_trendbars_response, on_error)

        def on_account_auth_response(result: Any) -> None:
            logger.info("ctrader_account_authenticated")
            self._authenticated = True

            # Запрашиваем список символов
            request = ProtoOASymbolsListReq()
            request.ctidTraderAccountId = self.account_id
            request.includeArchivedSymbols = False
            deferred = client.send(request)
            deferred.addCallbacks(on_symbols_response, on_error)

        def on_app_auth_response(result: Any) -> None:
            logger.info("ctrader_app_authenticated")

            # Авторизуем аккаунт
            request = ProtoOAAccountAuthReq()
            request.ctidTraderAccountId = self.account_id
            request.accessToken = self.access_token
            deferred = client.send(request)
            deferred.addCallbacks(on_account_auth_response, on_error)

        def on_connected(client_instance: Any) -> None:
            logger.info("ctrader_connected", host=host)

            # Авторизуем приложение
            request = ProtoOAApplicationAuthReq()
            request.clientId = self.client_id
            request.clientSecret = self.client_secret
            deferred = client_instance.send(request)
            deferred.addCallbacks(on_app_auth_response, on_error)

        def on_disconnected(client_instance: Any, reason: Any) -> None:
            logger.info("ctrader_disconnected", reason=str(reason))

        client.setConnectedCallback(on_connected)
        client.setDisconnectedCallback(on_disconnected)
        client.startService()

        try:
            reactor.run(installSignalHandlers=False)
        except Exception as e:
            logger.exception("ctrader_reactor_error")
            self._error = e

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

        # Реальные данные через Protobuf
        # Запускаем Twisted в отдельном потоке
        weeks_needed = max(1, (limit // (7 * 24 * 60)) + 1)
        thread = threading.Thread(
            target=self._run_twisted_client,
            args=(symbol, "historical", weeks_needed),
        )
        thread.start()
        thread.join(timeout=120)  # Таймаут 2 минуты

        if self._error:
            logger.error("ctrader_fetch_failed", error=str(self._error))
            raise self._error

        if not self._result:
            logger.warning("ctrader_no_data", symbol=symbol)
            return 0

        # Сохраняем свечи в БД
        from api.trading.services.candles import CandleService

        total_count = 0
        for trendbar in self._result[:limit]:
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

            if total_count % 10000 == 0:
                logger.info(
                    "ctrader_historical_progress",
                    symbol=symbol,
                    count=total_count,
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

        base_price = Decimal(BASE_PRICES.get(symbol.upper(), "1.00000"))

        now = datetime.now(tz=UTC)
        count = 0

        import random

        for i in range(limit):
            timestamp = now - timedelta(minutes=limit - i)

            # Volatility based on pair type (JPY pairs have higher pip value)
            volatility = (
                Decimal("0.05") if "JPY" in symbol.upper() else Decimal("0.0005")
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

    def _run_live_twisted_client(self, symbol: str) -> None:
        """Запустить Twisted клиент для live подписки."""
        from ctrader_open_api import Client, EndPoints, Protobuf, TcpProtocol
        from ctrader_open_api.messages.OpenApiMessages_pb2 import (
            ProtoOAApplicationAuthReq,
            ProtoOAAccountAuthReq,
            ProtoOASymbolsListReq,
            ProtoOASubscribeSpotsReq,
            ProtoOASubscribeLiveTrendbarReq,
            ProtoOASpotEvent,
        )
        from ctrader_open_api.messages.OpenApiCommonMessages_pb2 import (
            ProtoHeartbeatEvent,
        )
        from ctrader_open_api.messages.OpenApiModelMessages_pb2 import (
            ProtoOATrendbarPeriod,
        )
        from twisted.internet import reactor

        symbol_id: int | None = None
        correlation_id = str(uuid4())
        host = self._get_host()
        client = Client(host, EndPoints.PROTOBUF_PORT, TcpProtocol)

        def on_error(failure: Any) -> None:
            logger.error("ctrader_live_error", error=str(failure))
            self._error = Exception(str(failure))

        def on_message_received(client_instance: Any, message: Any) -> None:
            # Обрабатываем spot events
            if message.payloadType == ProtoOASpotEvent().payloadType:
                data = Protobuf.extract(message)
                
                # Проверяем пробития на каждом тике (реальное время)
                if hasattr(data, 'bid') and data.bid:
                    from api.trading.services.levels import LevelService
                    spot_price = Decimal(str(data.bid)) / Decimal("100000")
                    spot_time = datetime.fromtimestamp(
                        data.timestamp / 1000, tz=UTC
                    ) if hasattr(data, 'timestamp') and data.timestamp else datetime.now(tz=UTC)
                    
                    # Используем существующий event loop от Twisted asyncio reactor
                    try:
                        loop = asyncio.get_running_loop()
                        asyncio.ensure_future(
                            LevelService.check_level_breakout(
                                symbol=symbol,
                                current_price=spot_price,
                                current_time=spot_time,
                            ),
                            loop=loop,
                        )
                    except RuntimeError:
                        # Fallback если loop не запущен
                        pass
                
                # Обрабатываем завершённые свечи M1
                for trendbar in data.trendbar:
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
                    # Используем существующий event loop
                    try:
                        loop = asyncio.get_running_loop()
                        asyncio.ensure_future(
                            handle_candle_received(event),
                            loop=loop,
                        )
                    except RuntimeError:
                        pass

                    logger.debug(
                        "ctrader_live_candle",
                        symbol=symbol,
                        timestamp=str(candle["timestamp"]),
                        close=str(candle["close"]),
                    )

        def on_live_subscribed(result: Any) -> None:
            logger.info("ctrader_live_subscribed", symbol=symbol)

        def on_spots_subscribed(result: Any) -> None:
            logger.info("ctrader_spots_subscribed", symbol=symbol)
            # Подписываемся на live trendbars
            request = ProtoOASubscribeLiveTrendbarReq()
            request.ctidTraderAccountId = self.account_id
            request.symbolId = symbol_id
            request.period = ProtoOATrendbarPeriod.M1
            deferred = client.send(request)
            deferred.addCallbacks(on_live_subscribed, on_error)

        def on_symbols_response(result: Any) -> None:
            nonlocal symbol_id
            data = Protobuf.extract(result)
            for sym in data.symbol:
                if sym.symbolName == symbol:
                    symbol_id = sym.symbolId
                    break

            if not symbol_id:
                logger.error("ctrader_symbol_not_found", symbol=symbol)
                return

            logger.info("ctrader_symbol_found", symbol=symbol, symbol_id=symbol_id)

            # Подписываемся на spots
            request = ProtoOASubscribeSpotsReq()
            request.ctidTraderAccountId = self.account_id
            request.symbolId.append(symbol_id)
            request.subscribeToSpotTimestamp = True
            deferred = client.send(request)
            deferred.addCallbacks(on_spots_subscribed, on_error)

        def on_account_auth_response(result: Any) -> None:
            logger.info("ctrader_account_authenticated")
            request = ProtoOASymbolsListReq()
            request.ctidTraderAccountId = self.account_id
            request.includeArchivedSymbols = False
            deferred = client.send(request)
            deferred.addCallbacks(on_symbols_response, on_error)

        def on_app_auth_response(result: Any) -> None:
            logger.info("ctrader_app_authenticated")
            request = ProtoOAAccountAuthReq()
            request.ctidTraderAccountId = self.account_id
            request.accessToken = self.access_token
            deferred = client.send(request)
            deferred.addCallbacks(on_account_auth_response, on_error)

        def on_connected(client_instance: Any) -> None:
            logger.info("ctrader_connected", host=host)
            request = ProtoOAApplicationAuthReq()
            request.clientId = self.client_id
            request.clientSecret = self.client_secret
            deferred = client_instance.send(request)
            deferred.addCallbacks(on_app_auth_response, on_error)

        def on_disconnected(client_instance: Any, reason: Any) -> None:
            logger.info("ctrader_disconnected", reason=str(reason))
            self._running = False

        client.setConnectedCallback(on_connected)
        client.setDisconnectedCallback(on_disconnected)
        client.setMessageReceivedCallback(on_message_received)
        client.startService()

        try:
            reactor.run(installSignalHandlers=False)
        except Exception as e:
            logger.exception("ctrader_reactor_error")
            self._error = e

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

        # Реальные данные через Protobuf
        self._running = True
        thread = threading.Thread(
            target=self._run_live_twisted_client,
            args=(symbol,),
        )
        thread.start()

        # Ждём пока live feed работает
        while self._running and thread.is_alive():
            await asyncio.sleep(1)

        thread.join(timeout=5)
        logger.info("ctrader_live_stopped", symbol=symbol)

    async def _simulate_live_feed(self, symbol: str) -> None:
        """Симуляция live feed для демонстрации."""
        import random
        from uuid import uuid4

        logger.info("starting_simulated_live_feed", symbol=symbol)

        base_price = Decimal(BASE_PRICES.get(symbol.upper(), "1.00000"))
        correlation_id = str(uuid4())

        while True:
            # Volatility based on pair type (JPY pairs have higher pip value)
            volatility = (
                Decimal("0.05") if "JPY" in symbol.upper() else Decimal("0.0005")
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
        from api.trading.constants import SUPPORTED_SYMBOLS

        descriptions = {
            "EURUSD": "Euro vs US Dollar",
            "GBPUSD": "British Pound vs US Dollar",
            "AUDUSD": "Australian Dollar vs US Dollar",
            "NZDUSD": "New Zealand Dollar vs US Dollar",
            "USDJPY": "US Dollar vs Japanese Yen",
            "USDCAD": "US Dollar vs Canadian Dollar",
            "USDCHF": "US Dollar vs Swiss Franc",
        }
        return [
            {"symbol": sym, "description": descriptions.get(sym, sym)}
            for sym in SUPPORTED_SYMBOLS
        ]
