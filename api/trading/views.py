from __future__ import annotations

import logging
import os
from datetime import timedelta
from decimal import Decimal
from typing import TYPE_CHECKING

from django.db.models import Count, Max, Min
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import (
    OpenApiParameter,
    extend_schema,
    extend_schema_view,
)
from rest_framework import mixins, status
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.viewsets import GenericViewSet, ReadOnlyModelViewSet

from api.trading.filters import CandleFilter, LevelFilter
from api.trading.models import Candle, SupportResistanceLevel
from api.trading.pagination import CandleCursorPagination, LevelPagination
from api.trading.serializers import (
    CandleSerializer,
    SupportResistanceLevelSerializer,
    SymbolSerializer,
)
from bot.utils.notifications import notify_admins_sync

if TYPE_CHECKING:
    from rest_framework.request import Request

logger = logging.getLogger(__name__)


@extend_schema_view(
    list=extend_schema(
        summary="Список свечей",
        description="Получить список OHLCV свечей с фильтрацией по символу и времени.",
        parameters=[
            OpenApiParameter(
                name="symbol",
                description="Символ валютной пары (EURUSD, USDJPY)",
                required=True,
                type=str,
            ),
            OpenApiParameter(
                name="from_time",
                description="Начало периода (ISO 8601)",
                required=False,
                type=str,
            ),
            OpenApiParameter(
                name="to_time",
                description="Конец периода (ISO 8601)",
                required=False,
                type=str,
            ),
            OpenApiParameter(
                name="limit",
                description="Количество записей (1-1000)",
                required=False,
                type=int,
            ),
        ],
    ),
    retrieve=extend_schema(
        summary="Получить свечу",
        description="Получить одну свечу по ID.",
    ),
)
class CandleViewSet(ReadOnlyModelViewSet):
    """ViewSet для OHLCV свечей."""

    queryset = Candle.objects.all()
    serializer_class = CandleSerializer
    permission_classes = (AllowAny,)
    pagination_class = CandleCursorPagination
    filter_backends = (DjangoFilterBackend,)
    filterset_class = CandleFilter

    def get_queryset(self):
        return super().get_queryset().order_by("-timestamp")


@extend_schema_view(
    list=extend_schema(
        summary="Список уровней",
        description="Получить уровни поддержки и сопротивления.",
        parameters=[
            OpenApiParameter(
                name="symbol",
                description="Символ валютной пары",
                required=True,
                type=str,
            ),
            OpenApiParameter(
                name="level_type",
                description="Тип уровня (support, resistance)",
                required=False,
                type=str,
            ),
            OpenApiParameter(
                name="is_active",
                description="Только активные уровни",
                required=False,
                type=bool,
            ),
        ],
    ),
)
class LevelViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    GenericViewSet,
):
    """ViewSet для уровней поддержки/сопротивления."""

    queryset = SupportResistanceLevel.objects.all()
    serializer_class = SupportResistanceLevelSerializer
    permission_classes = (AllowAny,)
    pagination_class = LevelPagination
    filter_backends = (DjangoFilterBackend,)
    filterset_class = LevelFilter

    def get_queryset(self):
        return super().get_queryset().order_by("-formed_at")


@extend_schema_view(
    list=extend_schema(
        summary="Доступные символы",
        description="Получить список доступных валютных пар с статистикой.",
    ),
)
class SymbolViewSet(mixins.ListModelMixin, GenericViewSet):
    """ViewSet для списка доступных символов."""

    serializer_class = SymbolSerializer
    permission_classes = (AllowAny,)
    pagination_class = None

    def get_queryset(self):
        return (
            Candle.objects.values("symbol")
            .annotate(
                candle_count=Count("id"),
                first_candle=Min("timestamp"),
                last_candle=Max("timestamp"),
            )
            .order_by("symbol")
        )


class HealthViewSet(GenericViewSet):
    """Health check endpoint."""

    permission_classes = (AllowAny,)

    @extend_schema(
        summary="Health check",
        description="Проверка работоспособности API.",
        responses={
            200: {
                "type": "object",
                "properties": {"status": {"type": "string"}},
            }
        },
    )
    @action(detail=False, methods=["get"])
    def check(self, request: Request) -> Response:
        return Response({"status": "ok"}, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Seed test data",
        description="Создать тестовые данные (только для dev/test).",
        responses={201: {"type": "object"}},
    )
    @action(detail=False, methods=["post"])
    def seed(self, request: Request) -> Response:
        """Создать тестовые данные для smoke тестов."""
        # Только для dev/local окружения
        if os.getenv("ENVIRONMENT") not in ("local", "dev", "test", None):
            return Response(
                {"error": "Seed is disabled in production"},
                status=status.HTTP_403_FORBIDDEN,
            )

        now = timezone.now()
        symbol = request.data.get("symbol", "EURUSD")
        count = min(int(request.data.get("count", 10)), 100)

        # Создаём свечи
        candles_created = 0
        for i in range(count):
            ts = now - timedelta(minutes=i)
            base_price = (
                Decimal("1.08500") if symbol == "EURUSD" else Decimal("149.500")
            )
            _candle, created = Candle.objects.get_or_create(
                symbol=symbol,
                timestamp=ts,
                defaults={
                    "open": base_price + Decimal(str(i * 0.0001)),
                    "high": base_price + Decimal(str(i * 0.0001 + 0.001)),
                    "low": base_price + Decimal(str(i * 0.0001 - 0.001)),
                    "close": base_price + Decimal(str(i * 0.0001 + 0.0005)),
                    "volume": 1000 + i * 100,
                },
            )
            if created:
                candles_created += 1

        # Создаём уровни
        levels_created = 0
        for level_type, price_offset in [
            ("resistance", Decimal("0.01")),
            ("support", Decimal("-0.01")),
        ]:
            base = (
                Decimal("1.09000") if symbol == "EURUSD" else Decimal("150.000")
            )
            _level, created = SupportResistanceLevel.objects.get_or_create(
                symbol=symbol,
                level_type=level_type,
                price=base + price_offset,
                defaults={
                    "formed_at": now - timedelta(hours=1),
                    "is_active": True,
                },
            )
            if created:
                levels_created += 1

        # Notify admins about seed
        try:
            notify_admins_sync(
                f"<b>[SEED] Test data created</b>\n\n"
                f"Symbol: {symbol}\n"
                f"Candles: {candles_created}\n"
                f"Levels: {levels_created}"
            )
        except Exception:  # noqa: BLE001
            logger.debug("Failed to send seed notification")

        return Response(
            {
                "status": "seeded",
                "symbol": symbol,
                "candles_created": candles_created,
                "levels_created": levels_created,
            },
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(
        summary="Cleanup test data",
        description="Удалить тестовые данные (только для dev/test).",
        responses={200: {"type": "object"}},
    )
    @action(detail=False, methods=["delete"])
    def cleanup(self, request: Request) -> Response:
        """Удалить все данные (для smoke тестов)."""
        if os.getenv("ENVIRONMENT") not in ("local", "dev", "test", None):
            return Response(
                {"error": "Cleanup is disabled in production"},
                status=status.HTTP_403_FORBIDDEN,
            )

        symbol = request.query_params.get("symbol")
        if symbol:
            candles_deleted, _ = Candle.objects.filter(symbol=symbol).delete()
            levels_deleted, _ = SupportResistanceLevel.objects.filter(
                symbol=symbol
            ).delete()
        else:
            candles_deleted, _ = Candle.objects.all().delete()
            levels_deleted, _ = SupportResistanceLevel.objects.all().delete()

        # Notify admins about cleanup
        try:
            symbol_info = f" ({symbol})" if symbol else " (all symbols)"
            notify_admins_sync(
                f"<b>[CLEANUP] Data deleted</b>{symbol_info}\n\n"
                f"Candles: {candles_deleted}\n"
                f"Levels: {levels_deleted}"
            )
        except Exception:  # noqa: BLE001
            logger.debug("Failed to send cleanup notification")

        return Response(
            {
                "status": "cleaned",
                "candles_deleted": candles_deleted,
                "levels_deleted": levels_deleted,
            },
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        summary="Sync historical data",
        description="Загрузить исторические данные с cTrader (50000 свечей). "
        "Задача выполняется асинхронно через Celery. "
        "После загрузки подключитесь к WebSocket для получения snapshot.",
        request={
            "application/json": {
                "type": "object",
                "properties": {
                    "symbol": {
                        "type": "string",
                        "description": "Символ (EURUSD, USDJPY). Если не указан — все символы.",
                        "example": "EURUSD",
                    },
                    "async": {
                        "type": "boolean",
                        "description": "Запустить асинхронно (по умолчанию true).",
                        "default": True,
                    },
                },
            },
        },
        responses={200: {"type": "object"}},
    )
    @action(detail=False, methods=["post"])
    def sync(self, request: Request) -> Response:
        """Запустить синхронизацию исторических данных с cTrader."""
        from api.trading.tasks import sync_historical_data

        symbol = request.data.get("symbol")
        run_async = request.data.get("async", True)

        symbol_info = f" ({symbol})" if symbol else " (all symbols)"

        if run_async:
            # Запускаем через Celery (отдельный процесс, обходит ReactorNotRestartable)
            task = sync_historical_data.apply_async(
                args=[symbol], queue="trading"
            )

            try:
                notify_admins_sync(
                    f"<b>[SYNC] Started</b>{symbol_info}\n\n"
                    f"Task ID: {task.id}\n"
                    f"Status: queued"
                )
            except Exception:  # noqa: BLE001
                logger.debug("Failed to send sync notification")

            return Response(
                {
                    "status": "started",
                    "task_id": task.id,
                    "message": f"Sync task queued{symbol_info}. "
                    "Check Celery logs for progress.",
                    "next_step": "Wait ~30 sec, then connect to WebSocket: "
                    "ws://HOST:PORT/ws/trading/EURUSD/",
                },
                status=status.HTTP_202_ACCEPTED,
            )

        # Синхронный режим (может не работать при повторных вызовах)
        try:
            result = sync_historical_data(symbol)

            try:
                total_candles = sum(
                    r.get("count", 0)
                    for r in result.values()
                    if r.get("status") == "success"
                )
                notify_admins_sync(
                    f"<b>[SYNC] Historical data loaded</b>{symbol_info}\n\n"
                    f"Total candles: {total_candles}\n"
                    f"Result: {result}"
                )
            except Exception:  # noqa: BLE001
                logger.debug("Failed to send sync notification")

            return Response(
                {
                    "status": "synced",
                    "result": result,
                    "next_step": "Connect to WebSocket to get snapshot: "
                    "ws://HOST:PORT/ws/trading/EURUSD/",
                },
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            logger.exception("sync_failed", error=str(e))
            return Response(
                {"status": "error", "error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @extend_schema(
        summary="Recalculate levels",
        description="Пересчитать уровни поддержки/сопротивления.",
        request={
            "application/json": {
                "type": "object",
                "properties": {
                    "symbol": {
                        "type": "string",
                        "description": "Символ (EURUSD, USDJPY). Если не указан — все символы.",
                        "example": "EURUSD",
                    },
                },
            },
        },
        responses={200: {"type": "object"}},
    )
    @action(detail=False, methods=["post"])
    def recalculate(self, request: Request) -> Response:
        """Запустить пересчёт уровней поддержки/сопротивления."""
        from api.trading.tasks import recalculate_levels

        symbol = request.data.get("symbol")

        try:
            result = recalculate_levels(symbol)

            return Response(
                {
                    "status": "recalculated",
                    "result": result,
                },
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            logger.exception("recalculate_failed", error=str(e))
            return Response(
                {"status": "error", "error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
