from __future__ import annotations

import zoneinfo

from rest_framework import serializers

from api.config.application import TIME_ZONE
from api.trading.models import Candle, SupportResistanceLevel

MOSCOW_TZ = zoneinfo.ZoneInfo(TIME_ZONE)


class LocalDateTimeField(serializers.DateTimeField):
    """DateTimeField с конвертацией в локальную таймзону."""

    def to_representation(self, value):
        if value is not None:
            value = value.astimezone(MOSCOW_TZ)
        return super().to_representation(value)


class CandleSerializer(serializers.ModelSerializer):
    """Serializer для свечи OHLCV."""

    timestamp = LocalDateTimeField()

    class Meta:
        model = Candle
        fields = (
            "id",
            "symbol",
            "timestamp",
            "open",
            "high",
            "low",
            "close",
            "volume",
        )
        read_only_fields = fields


class SupportResistanceLevelSerializer(serializers.ModelSerializer):
    """Serializer для уровня поддержки/сопротивления."""

    formed_at = LocalDateTimeField()
    broken_at = LocalDateTimeField(allow_null=True)

    class Meta:
        model = SupportResistanceLevel
        fields = (
            "id",
            "symbol",
            "level_type",
            "price",
            "formed_at",
            "broken_at",
            "is_active",
        )
        read_only_fields = fields


class SymbolSerializer(serializers.Serializer):
    """Serializer для списка доступных символов."""

    symbol = serializers.CharField()
    candle_count = serializers.IntegerField()
    first_candle = LocalDateTimeField()
    last_candle = LocalDateTimeField()
