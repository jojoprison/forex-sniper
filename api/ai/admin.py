from __future__ import annotations

from django.contrib import admin, messages
from django.utils.html import format_html

from .models import AIRequest, AIResponse, LLMModel, LLMProviderConfig


@admin.register(LLMProviderConfig)
class LLMProviderConfigAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "provider",
        "model_code",
        "model",
        "temperature",
        "max_tokens",
        "is_active",
        "updated_at",
        "cache_status",
    )
    list_filter = ("provider", "is_active")
    search_fields = ("name", "model__code", "model__title")
    list_editable = ("is_active",)
    ordering = ("-is_active", "-updated_at")

    fieldsets = (
        (None, {"fields": ("name", "provider", "model")}),
        ("Generation", {"fields": ("temperature", "max_tokens")}),
        ("Flags", {"fields": ("is_active",)}),
    )

    actions = ["warm_cache"]

    def cache_status(self, obj: LLMProviderConfig) -> str:
        cached = LLMProviderConfig.get_cached_config()
        if not obj.is_active:
            return format_html('<span style="color: #888;">Неактивен</span>')
        if not cached:
            return format_html('<span style="color: red;">Не в кэше</span>')
        matches = (
            cached.get("provider") == obj.provider
            and cached.get("model", "") == (obj.model.code if obj.model else "")
            and float(cached.get("temperature", obj.temperature))
            == float(obj.temperature)
            and int(cached.get("max_tokens", obj.max_tokens))
            == int(obj.max_tokens)
        )
        if matches:
            return format_html('<span style="color: green;">В кэше</span>')
        return format_html('<span style="color: orange;">Устарел</span>')

    def model_code(self, obj: LLMProviderConfig) -> str:
        return obj.model.code if obj.model else ""

    model_code.short_description = "Model"

    cache_status.short_description = "Статус кэша"

    def warm_cache(self, request, queryset) -> None:
        LLMProviderConfig.get_active_config()
        messages.success(request, "Кэш конфигурации LLM успешно прогрет")

    warm_cache.short_description = "Прогреть кэш конфигурации LLM сейчас"

    def save_model(self, request, obj, form, change) -> None:  # type: ignore[override]
        super().save_model(request, obj, form, change)
        # Единственный активный конфиг поддерживается в модели.save()
        # Здесь ничего больше не требуется.


@admin.register(LLMModel)
class LLMModelAdmin(admin.ModelAdmin):
    list_display = ("id", "provider", "code", "title", "is_image")
    list_filter = ("provider", "is_image")
    search_fields = ("code", "title")


@admin.register(AIRequest)
class AIRequestAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "task_type",
        "provider",
        "model",
        "user",
        "created_at",
        "started_at",
        "finished_at",
        "total_tokens",
    )
    list_filter = (
        "task_type",
        "provider",
        "model",
        "created_at",
        "started_at",
        "finished_at",
    )
    search_fields = (
        "id",
        "task_type",
        "provider",
        "model",
        "user__username",
        "user__telegram_id",
    )


@admin.register(AIResponse)
class AIResponseAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "request",
        "status",
        "created_at",
    )
    list_filter = (
        "status",
        "created_at",
    )
    search_fields = (
        "id",
        "request__id",
    )
