from __future__ import annotations

from django.contrib import admin
from django.utils.html import format_html

from api.trading.models import Candle, EventLog, SupportResistanceLevel

# Настройка заголовков админки
admin.site.site_header = "Trading API — Админка"
admin.site.site_title = "Trading API"
admin.site.index_title = "Управление данными"


@admin.register(Candle)
class CandleAdmin(admin.ModelAdmin):
    """Управление свечами OHLCV."""

    list_display = (
        "symbol",
        "timestamp",
        "open",
        "high",
        "low",
        "close",
        "volume",
        "price_change_display",
    )
    list_filter = ("symbol",)
    search_fields = ("symbol",)
    ordering = ("-timestamp",)
    date_hierarchy = "timestamp"
    list_per_page = 50

    fieldsets = (
        (
            "Основное",
            {
                "fields": ("symbol", "timestamp"),
            },
        ),
        (
            "Цены (OHLC)",
            {
                "fields": (("open", "close"), ("high", "low")),
                "description": "Цены открытия, максимум, минимум, закрытия",
            },
        ),
        (
            "Объём",
            {
                "fields": ("volume",),
            },
        ),
    )

    @admin.display(description="Изменение")
    def price_change_display(self, obj):
        """Показать изменение цены с цветом."""
        change = obj.close - obj.open
        if change > 0:
            return format_html(
                '<span style="color: green;">▲ +{}</span>', change
            )
        if change < 0:
            return format_html('<span style="color: red;">▼ {}</span>', change)
        return format_html('<span style="color: gray;">—</span>')


@admin.register(SupportResistanceLevel)
class SupportResistanceLevelAdmin(admin.ModelAdmin):
    """Управление уровнями поддержки и сопротивления."""

    list_display = (
        "symbol",
        "level_type_display",
        "price",
        "formed_at",
        "broken_at",
        "status_display",
    )
    list_filter = ("symbol", "level_type", "is_active")
    search_fields = ("symbol",)
    ordering = ("-formed_at",)
    date_hierarchy = "formed_at"
    list_per_page = 50

    fieldsets = (
        (
            "Основное",
            {
                "fields": ("symbol", "level_type", "price"),
            },
        ),
        (
            "Статус",
            {
                "fields": ("is_active", "formed_at", "broken_at"),
                "description": "Активен ли уровень. После пробоя уровень активен ещё 30 минут.",
            },
        ),
        (
            "Связи",
            {
                "fields": ("source_candle",),
                "classes": ("collapse",),
            },
        ),
    )

    @admin.display(description="Тип")
    def level_type_display(self, obj):
        """Показать тип уровня с цветом."""
        if obj.level_type == "resistance":
            return format_html(
                '<span style="color: red; font-weight: bold;">▲ Сопротивление</span>'
            )
        return format_html(
            '<span style="color: green; font-weight: bold;">▼ Поддержка</span>'
        )

    @admin.display(description="Статус", boolean=True)
    def status_display(self, obj):
        """Показать статус уровня."""
        return obj.is_active


@admin.register(EventLog)
class EventLogAdmin(admin.ModelAdmin):
    """Лог событий системы (только просмотр)."""

    list_display = (
        "short_event_id",
        "event_type_display",
        "source",
        "short_correlation_id",
        "created_at",
    )
    list_filter = ("event_type", "source")
    search_fields = ("event_id", "correlation_id")
    ordering = ("-created_at",)
    date_hierarchy = "created_at"
    list_per_page = 100

    readonly_fields = (
        "event_id",
        "correlation_id",
        "event_type",
        "source",
        "payload_formatted",
        "created_at",
    )

    fieldsets = (
        (
            "Идентификация",
            {
                "fields": ("event_id", "correlation_id"),
            },
        ),
        (
            "Событие",
            {
                "fields": ("event_type", "source", "created_at"),
            },
        ),
        (
            "Данные",
            {
                "fields": ("payload_formatted",),
                "description": "JSON с полезной нагрузкой события",
            },
        ),
    )

    def has_add_permission(self, request) -> bool:
        """Запретить создание событий вручную."""
        return False

    def has_change_permission(self, request, obj=None) -> bool:
        """Запретить редактирование событий."""
        return False

    @admin.display(description="ID события")
    def short_event_id(self, obj):
        """Короткий ID события."""
        return obj.event_id[:8] + "..."

    @admin.display(description="ID корреляции")
    def short_correlation_id(self, obj):
        """Короткий ID корреляции."""
        if obj.correlation_id:
            return obj.correlation_id[:8] + "..."
        return "—"

    @admin.display(description="Тип")
    def event_type_display(self, obj):
        """Показать тип события с цветом."""
        colors = {
            "candle_received": "blue",
            "level_created": "green",
            "level_broken": "orange",
            "level_deactivated": "gray",
        }
        color = colors.get(obj.event_type, "black")
        return format_html(
            '<span style="color: {};">{}</span>', color, obj.event_type
        )

    @admin.display(description="Данные (JSON)")
    def payload_formatted(self, obj):
        """Форматированный JSON."""
        import json

        formatted = json.dumps(obj.payload, indent=2, ensure_ascii=False)
        return format_html(
            '<pre style="margin: 0; white-space: pre-wrap;">{}</pre>', formatted
        )
