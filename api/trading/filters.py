from __future__ import annotations

import django_filters

from api.trading.models import Candle, SupportResistanceLevel


class CandleFilter(django_filters.FilterSet):
    """Фильтры для свечей."""

    symbol = django_filters.CharFilter(lookup_expr="iexact")
    from_time = django_filters.IsoDateTimeFilter(
        field_name="timestamp",
        lookup_expr="gte",
    )
    to_time = django_filters.IsoDateTimeFilter(
        field_name="timestamp",
        lookup_expr="lte",
    )

    class Meta:
        model = Candle
        fields = ["symbol", "from_time", "to_time"]


class LevelFilter(django_filters.FilterSet):
    """Фильтры для уровней."""

    symbol = django_filters.CharFilter(lookup_expr="iexact")
    level_type = django_filters.ChoiceFilter(
        choices=SupportResistanceLevel.LevelType.choices,
    )
    is_active = django_filters.BooleanFilter()

    class Meta:
        model = SupportResistanceLevel
        fields = ["symbol", "level_type", "is_active"]
