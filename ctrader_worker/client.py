"""cTrader Open API Client.

Использует официальный SDK ctrader-open-api для подключения к cTrader.
Публикует данные в Redis для потребления основным приложением.
"""

from __future__ import annotations

import calendar
import datetime
import json
import threading
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import uuid4

import redis
import structlog
from ctrader_open_api import Client, EndPoints, Protobuf, TcpProtocol
from ctrader_open_api.messages.OpenApiCommonMessages_pb2 import (
    ProtoHeartbeatEvent,
)
from ctrader_open_api.messages.OpenApiMessages_pb2 import (
    ProtoOAAccountAuthReq,
    ProtoOAAccountAuthRes,
    ProtoOAApplicationAuthReq,
    ProtoOAApplicationAuthRes,
    ProtoOAGetTrendbarsReq,
    ProtoOAGetTrendbarsRes,
    ProtoOASpotEvent,
    ProtoOASubscribeLiveTrendbarReq,
    ProtoOASubscribeSpotsReq,
    ProtoOASymbolsListReq,
    ProtoOASymbolsListRes,
)
from ctrader_open_api.messages.OpenApiModelMessages_pb2 import (
    ProtoOATrendbarPeriod,
)
from twisted.internet import reactor

if TYPE_CHECKING:
    from twisted.internet.defer import Deferred

from ctrader_worker.config import (
    CANDLE_CHANNEL,
    CTRADER_ACCESS_TOKEN,
    CTRADER_ACCOUNT_ID,
    CTRADER_CLIENT_ID,
    CTRADER_CLIENT_SECRET,
    CTRADER_HOST_TYPE,
    HISTORICAL_CANDLES_LIMIT,
    REDIS_URL,
    STATUS_CHANNEL,
    SYMBOL_CHANNEL,
    SYMBOLS,
)

logger = structlog.get_logger(__name__)

# Mapping timeframe strings to ProtoOATrendbarPeriod
TIMEFRAME_MAP = {
    "M1": ProtoOATrendbarPeriod.M1,
    "M5": ProtoOATrendbarPeriod.M5,
    "M15": ProtoOATrendbarPeriod.M15,
    "M30": ProtoOATrendbarPeriod.M30,
    "H1": ProtoOATrendbarPeriod.H1,
    "H4": ProtoOATrendbarPeriod.H4,
    "D1": ProtoOATrendbarPeriod.D1,
}

# Max time range for M1 in milliseconds (21 days as per cTrader docs)
MAX_M1_RANGE_MS = 21 * 24 * 60 * 60 * 1000


class CTraderWorker:
    """Worker для получения данных из cTrader и публикации в Redis."""

    def __init__(self) -> None:
        self.client_id = CTRADER_CLIENT_ID
        self.client_secret = CTRADER_CLIENT_SECRET
        self.access_token = CTRADER_ACCESS_TOKEN
        self.account_id = int(CTRADER_ACCOUNT_ID) if CTRADER_ACCOUNT_ID else 0
        self.symbols = SYMBOLS
        self.timeframe = ProtoOATrendbarPeriod.M1

        # Выбор хоста (demo или live)
        self.host = (
            EndPoints.PROTOBUF_LIVE_HOST
            if CTRADER_HOST_TYPE.lower() == "live"
            else EndPoints.PROTOBUF_DEMO_HOST
        )

        # cTrader client
        self.client: Client | None = None

        # Redis client
        self.redis_client = redis.from_url(REDIS_URL, decode_responses=True)

        # Symbol ID mapping (symbol_name -> symbol_id)
        self.symbol_ids: dict[str, int] = {}

        # Флаги состояния
        self._authenticated = False
        self._symbols_loaded = False

        logger.info(
            "ctrader_worker_init",
            host=self.host,
            account_id=self.account_id,
            symbols=self.symbols,
        )

    def start(self) -> None:
        """Запустить worker."""
        if not self._validate_credentials():
            logger.error("ctrader_invalid_credentials")
            return

        logger.info("ctrader_worker_starting")

        # Создаём клиент
        self.client = Client(self.host, EndPoints.PROTOBUF_PORT, TcpProtocol)

        # Устанавливаем callbacks
        self.client.setConnectedCallback(self._on_connected)
        self.client.setDisconnectedCallback(self._on_disconnected)
        self.client.setMessageReceivedCallback(self._on_message_received)

        # Запускаем сервис
        self.client.startService()

        # Публикуем статус
        self._publish_status("starting")

        # Запускаем Twisted reactor
        reactor.run()

    def stop(self) -> None:
        """Остановить worker."""
        logger.info("ctrader_worker_stopping")
        self._publish_status("stopping")

        if reactor.running:
            reactor.stop()

    def _validate_credentials(self) -> bool:
        """Проверить наличие всех необходимых credentials."""
        return bool(
            self.client_id
            and self.client_secret
            and self.access_token
            and self.account_id
        )

    def _on_connected(self, client: Client) -> None:
        """Callback при подключении."""
        logger.info("ctrader_connected")
        self._publish_status("connected")

        # Отправляем Application Auth
        request = ProtoOAApplicationAuthReq()
        request.clientId = self.client_id
        request.clientSecret = self.client_secret

        deferred: Deferred = client.send(request)
        deferred.addCallbacks(self._on_app_auth_response, self._on_error)

    def _on_disconnected(self, client: Client, reason: Any) -> None:
        """Callback при отключении."""
        logger.warning("ctrader_disconnected", reason=str(reason))
        self._publish_status("disconnected")
        self._authenticated = False

    def _on_error(self, failure: Any) -> None:
        """Callback для ошибок."""
        logger.error("ctrader_error", error=str(failure))
        self._publish_status("error", error=str(failure))

    def _on_app_auth_response(self, result: Any) -> None:
        """Обработка ответа на Application Auth."""
        logger.info("ctrader_app_authenticated")

        # Теперь отправляем Account Auth
        request = ProtoOAAccountAuthReq()
        request.ctidTraderAccountId = self.account_id
        request.accessToken = self.access_token

        deferred: Deferred = self.client.send(request)
        deferred.addCallbacks(self._on_account_auth_response, self._on_error)

    def _on_account_auth_response(self, result: Any) -> None:
        """Обработка ответа на Account Auth."""
        logger.info("ctrader_account_authenticated")
        self._authenticated = True
        self._publish_status("authenticated")

        # Запрашиваем список символов
        request = ProtoOASymbolsListReq()
        request.ctidTraderAccountId = self.account_id
        request.includeArchivedSymbols = False

        deferred: Deferred = self.client.send(request)
        deferred.addCallbacks(self._on_symbols_response, self._on_error)

    def _on_symbols_response(self, result: Any) -> None:
        """Обработка списка символов."""
        symbols_data = Protobuf.extract(result)
        logger.info(
            "ctrader_symbols_received",
            count=len(symbols_data.symbol),
        )

        # Находим ID нужных символов
        for symbol in symbols_data.symbol:
            if symbol.symbolName in self.symbols:
                self.symbol_ids[symbol.symbolName] = symbol.symbolId
                logger.info(
                    "ctrader_symbol_found",
                    name=symbol.symbolName,
                    id=symbol.symbolId,
                )

        self._symbols_loaded = True

        # Публикуем список символов
        self._publish_symbols()

        # Загружаем исторические данные и подписываемся на live
        for symbol_name in self.symbols:
            if symbol_name in self.symbol_ids:
                self._fetch_historical_candles(symbol_name)
                self._subscribe_live(symbol_name)

    def _fetch_historical_candles(self, symbol_name: str) -> None:
        """Запросить исторические свечи."""
        symbol_id = self.symbol_ids.get(symbol_name)
        if not symbol_id:
            logger.warning(
                "ctrader_symbol_not_found",
                symbol=symbol_name,
            )
            return

        logger.info(
            "ctrader_fetching_historical",
            symbol=symbol_name,
            limit=HISTORICAL_CANDLES_LIMIT,
        )

        # cTrader ограничивает M1 данные 21 днями за запрос
        # Делаем несколько запросов если нужно больше
        now = datetime.datetime.utcnow()
        to_timestamp = int(calendar.timegm(now.utctimetuple())) * 1000

        # Для M1 максимум 21 день за запрос
        from_timestamp = to_timestamp - MAX_M1_RANGE_MS

        request = ProtoOAGetTrendbarsReq()
        request.ctidTraderAccountId = self.account_id
        request.symbolId = symbol_id
        request.period = self.timeframe
        request.fromTimestamp = from_timestamp
        request.toTimestamp = to_timestamp

        deferred: Deferred = self.client.send(request)
        deferred.addCallbacks(
            lambda r: self._on_trendbars_response(r, symbol_name),
            self._on_error,
        )

    def _on_trendbars_response(self, result: Any, symbol_name: str) -> None:
        """Обработка исторических свечей."""
        trendbars = Protobuf.extract(result)
        count = len(trendbars.trendbar)

        logger.info(
            "ctrader_historical_received",
            symbol=symbol_name,
            count=count,
        )

        # Преобразуем и публикуем каждую свечу
        for trendbar in trendbars.trendbar:
            candle = self._transform_trendbar(trendbar, symbol_name)
            self._publish_candle(candle)

        self._publish_status(
            "historical_loaded",
            symbol=symbol_name,
            count=count,
        )

    def _subscribe_live(self, symbol_name: str) -> None:
        """Подписаться на live данные."""
        symbol_id = self.symbol_ids.get(symbol_name)
        if not symbol_id:
            return

        logger.info("ctrader_subscribing_live", symbol=symbol_name)

        # Сначала подписываемся на spots (обязательно перед trendbars)
        spots_request = ProtoOASubscribeSpotsReq()
        spots_request.ctidTraderAccountId = self.account_id
        spots_request.symbolId.append(symbol_id)
        spots_request.subscribeToSpotTimestamp = True

        deferred: Deferred = self.client.send(spots_request)
        deferred.addCallbacks(
            lambda r: self._on_spots_subscribed(r, symbol_name),
            self._on_error,
        )

    def _on_spots_subscribed(self, result: Any, symbol_name: str) -> None:
        """Callback после подписки на spots."""
        symbol_id = self.symbol_ids.get(symbol_name)
        if not symbol_id:
            return

        logger.info("ctrader_spots_subscribed", symbol=symbol_name)

        # Теперь подписываемся на live trendbars
        trendbar_request = ProtoOASubscribeLiveTrendbarReq()
        trendbar_request.ctidTraderAccountId = self.account_id
        trendbar_request.symbolId = symbol_id
        trendbar_request.period = self.timeframe

        deferred: Deferred = self.client.send(trendbar_request)
        deferred.addCallbacks(
            lambda r: self._on_live_subscribed(r, symbol_name),
            self._on_error,
        )

    def _on_live_subscribed(self, result: Any, symbol_name: str) -> None:
        """Callback после подписки на live trendbars."""
        logger.info("ctrader_live_subscribed", symbol=symbol_name)
        self._publish_status("live_subscribed", symbol=symbol_name)

    def _on_message_received(self, client: Client, message: Any) -> None:
        """Обработка всех входящих сообщений."""
        # Игнорируем служебные сообщения
        if message.payloadType in [
            ProtoHeartbeatEvent().payloadType,
            ProtoOAAccountAuthRes().payloadType,
            ProtoOAApplicationAuthRes().payloadType,
            ProtoOASymbolsListRes().payloadType,
            ProtoOAGetTrendbarsRes().payloadType,
        ]:
            return

        # Обрабатываем spot events (содержат закрытые свечи)
        if message.payloadType == ProtoOASpotEvent().payloadType:
            self._handle_spot_event(message)

    def _handle_spot_event(self, message: Any) -> None:
        """Обработка spot event (live данные)."""
        spot = Protobuf.extract(message)

        # Находим имя символа по ID
        symbol_name = None
        for name, sid in self.symbol_ids.items():
            if sid == spot.symbolId:
                symbol_name = name
                break

        if not symbol_name:
            return

        # Проверяем есть ли закрытая свеча
        if spot.trendbar:
            for trendbar in spot.trendbar:
                candle = self._transform_trendbar(trendbar, symbol_name)
                self._publish_candle(candle)

                logger.info(
                    "ctrader_live_candle",
                    symbol=symbol_name,
                    timestamp=candle["timestamp"],
                    close=candle["close"],
                )

    def _transform_trendbar(
        self,
        trendbar: Any,
        symbol_name: str,
    ) -> dict[str, Any]:
        """Преобразовать trendbar в формат свечи."""
        # Время в минутах UTC → datetime
        open_time = datetime.datetime.fromtimestamp(
            trendbar.utcTimestampInMinutes * 60,
            tz=datetime.timezone.utc,
        )

        # Цены хранятся в относительном формате
        # low - базовая цена, остальные - дельты от low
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
            "event_id": str(uuid4()),
            "symbol": symbol_name,
            "timestamp": open_time.isoformat(),
            "open": str(open_price),
            "high": str(high_price),
            "low": str(low_price),
            "close": str(close_price),
            "volume": trendbar.volume,
        }

    def _publish_candle(self, candle: dict[str, Any]) -> None:
        """Опубликовать свечу в Redis."""
        try:
            self.redis_client.publish(CANDLE_CHANNEL, json.dumps(candle))
        except redis.RedisError as e:
            logger.error("redis_publish_error", error=str(e))

    def _publish_symbols(self) -> None:
        """Опубликовать список символов в Redis."""
        symbols_data = [
            {"symbol": name, "symbol_id": sid}
            for name, sid in self.symbol_ids.items()
        ]
        try:
            self.redis_client.publish(SYMBOL_CHANNEL, json.dumps(symbols_data))
        except redis.RedisError as e:
            logger.error("redis_publish_error", error=str(e))

    def _publish_status(self, status: str, **kwargs: Any) -> None:
        """Опубликовать статус в Redis."""
        status_data = {
            "status": status,
            "timestamp": datetime.datetime.utcnow().isoformat(),
            **kwargs,
        }
        try:
            self.redis_client.publish(STATUS_CHANNEL, json.dumps(status_data))
        except redis.RedisError as e:
            logger.error("redis_publish_error", error=str(e))


def run_worker() -> None:
    """Запустить cTrader worker в отдельном потоке."""
    worker = CTraderWorker()

    def run_in_thread() -> None:
        worker.start()

    thread = threading.Thread(target=run_in_thread, daemon=True)
    thread.start()
    return worker
