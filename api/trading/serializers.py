from __future__ import annotations

from rest_framework import serializers

from api.trading.models import Candle, SupportResistanceLevel


class CandleSerializer(serializers.ModelSerializer):
    """Serializer для свечи OHLCV."""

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
    first_candle = serializers.DateTimeField()
    last_candle = serializers.DateTimeField()
