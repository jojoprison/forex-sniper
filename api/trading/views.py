from __future__ import annotations

from typing import TYPE_CHECKING

from django.db.models import Count, Max, Min
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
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

if TYPE_CHECKING:
    from rest_framework.request import Request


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
        responses={200: {"type": "object", "properties": {"status": {"type": "string"}}}},
    )
    @action(detail=False, methods=["get"])
    def check(self, request: "Request") -> Response:
        return Response({"status": "ok"}, status=status.HTTP_200_OK)
