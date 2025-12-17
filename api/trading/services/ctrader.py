from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
from decimal import Decimal
from os import getenv

from api.config.logging import get_logger
from api.trading.events.handlers import handle_candle_received
from api.trading.events.types import CandleReceived

logger = get_logger(__name__)

CTRADER_CLIENT_ID = getenv("CTRADER_CLIENT_ID", "")
CTRADER_CLIENT_SECRET = getenv("CTRADER_CLIENT_SECRET", "")
CTRADER_ACCESS_TOKEN = getenv("CTRADER_ACCESS_TOKEN", "")
CTRADER_ACCOUNT_ID = getenv("CTRADER_ACCOUNT_ID", "")
CTRADER_HOST = getenv("CTRADER_HOST", "demo.ctraderapi.com")
CTRADER_PORT = int(getenv("CTRADER_PORT", "5035"))


def has_ctrader_credentials() -> bool:
    """Проверить наличие cTrader credentials."""
    return bool(
        CTRADER_CLIENT_ID
        and CTRADER_CLIENT_SECRET
        and CTRADER_ACCESS_TOKEN
        and CTRADER_ACCOUNT_ID
    )


class CTraderClient:
    """Клиент для cTrader Open API.

    cTrader Open API использует Protobuf over TCP/SSL.
    Документация: https://help.ctrader.com/open-api/

    Архитектура интеграции:
    - Реальные данные: ctrader_worker (отдельный сервис) → Redis Pub/Sub → CTraderRedisConsumer
    - Mock данные: генерируются локально если credentials не настроены

    При наличии credentials данные приходят автоматически от ctrader_worker сервиса
    через Redis. Этот клиент используется для:
    1. Проверки наличия credentials
    2. Генерации mock данных для разработки/тестирования
    3. Получения списка символов
    """

    def __init__(self) -> None:
        self.client_id = CTRADER_CLIENT_ID
        self.client_secret = CTRADER_CLIENT_SECRET
        self.access_token = CTRADER_ACCESS_TOKEN
        self.account_id = CTRADER_ACCOUNT_ID
        self.host = CTRADER_HOST
        self.port = CTRADER_PORT
        self._connected = False
        self._use_real_data = has_ctrader_credentials()

    async def connect(self) -> None:
        """Установить соединение с cTrader API.

        При наличии credentials данные приходят от ctrader_worker через Redis.
        Без credentials используются mock данные.
        """
        if not self._use_real_data:
            logger.warning(
                "ctrader_no_credentials",
                message="cTrader credentials not configured, using mock data",
            )
            return

        # С реальными credentials данные идут через ctrader_worker → Redis
        logger.info(
            "ctrader_real_mode",
            message="Real data mode - data comes from ctrader_worker via Redis",
            host=self.host,
        )
        self._connected = True

    async def disconnect(self) -> None:
        """Закрыть соединение."""
        self._connected = False
        logger.info("ctrader_disconnected")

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
