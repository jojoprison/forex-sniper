from __future__ import annotations

from django.contrib import admin

from api.trading.models import Candle, EventLog, SupportResistanceLevel


@admin.register(Candle)
class CandleAdmin(admin.ModelAdmin):
    list_display = (
        "symbol",
        "timestamp",
        "open",
        "high",
        "low",
        "close",
        "volume",
    )
    list_filter = ("symbol",)
    search_fields = ("symbol",)
    ordering = ("-timestamp",)
    date_hierarchy = "timestamp"


@admin.register(SupportResistanceLevel)
class SupportResistanceLevelAdmin(admin.ModelAdmin):
    list_display = (
        "symbol",
        "level_type",
        "price",
        "formed_at",
        "broken_at",
        "is_active",
    )
    list_filter = ("symbol", "level_type", "is_active")
    search_fields = ("symbol",)
    ordering = ("-formed_at",)
    date_hierarchy = "formed_at"


@admin.register(EventLog)
class EventLogAdmin(admin.ModelAdmin):
    list_display = (
        "event_id",
        "event_type",
        "source",
        "correlation_id",
        "created_at",
    )
    list_filter = ("event_type", "source")
    search_fields = ("event_id", "correlation_id")
    ordering = ("-created_at",)
    date_hierarchy = "created_at"
    readonly_fields = ("event_id", "correlation_id", "event_type", "source", "payload", "created_at")
