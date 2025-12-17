from __future__ import annotations

from asgiref.sync import sync_to_async
from django.conf import settings
from django.core.cache import cache
from django.db import models
from django.db.utils import OperationalError, ProgrammingError

from api.ai.choices import AIResponseStatus, AITaskType
from api.common.models import TimeStampedModel

AI_ACTIVE_CONFIG_CACHE_KEY = "ai_active_config"


# TODO move to ai.choices.py
class LLMProvider(models.TextChoices):
    OPENAI = "openai", "OpenAI"
    GEMINI = "gemini", "Google Gemini"
    QWEN = "qwen", "Qwen (DashScope)"
    OPENROUTER = "openrouter", "OpenRouter"


class LLMModel(models.Model):
    provider = models.CharField(max_length=32, choices=LLMProvider.choices)
    code = models.CharField(max_length=128, unique=True)
    title = models.CharField(max_length=255)
    is_image = models.BooleanField(default=False)
    extra_config = models.JSONField(blank=True, default=dict)

    class Meta:
        verbose_name = "LLM model"
        verbose_name_plural = "LLM models"

    def __str__(self) -> str:  # pragma: no cover
        return f"{self.code} ({self.get_provider_display()})"


class LLMProviderConfig(models.Model):
    name = models.CharField(max_length=100, default="Default LLM Config")
    provider = models.CharField(max_length=32, choices=LLMProvider.choices)
    model = models.ForeignKey(
        "ai.LLMModel",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="configs",
    )
    temperature = models.FloatField(default=0.7)
    max_tokens = models.PositiveIntegerField(default=1000)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # TODO все перевести на русский для админки
    class Meta:
        verbose_name = "LLM configuration"
        verbose_name_plural = "LLM configurations"
        ordering = ("-is_active", "-updated_at")

    def __str__(self) -> str:  # pragma: no cover
        return f"{self.name} ({self.provider})"

    def save(self, *args, **kwargs) -> None:
        super().save(*args, **kwargs)
        if self.is_active:
            # Deactivate all others
            LLMProviderConfig.objects.exclude(pk=self.pk).filter(
                is_active=True,
            ).update(is_active=False)
        # Invalidate cache
        cache.delete(AI_ACTIVE_CONFIG_CACHE_KEY)

    @classmethod
    def get_cached_config(cls) -> dict | None:
        return cache.get(AI_ACTIVE_CONFIG_CACHE_KEY)

    @classmethod
    def get_active_config(cls) -> dict:
        cached = cache.get(AI_ACTIVE_CONFIG_CACHE_KEY)
        if cached is not None:
            return cached
        try:
            obj = (
                cls.objects.filter(is_active=True).first()
                or cls.objects.order_by("-updated_at").first()
            )
            if not obj:
                raise cls.DoesNotExist
            model_code = obj.model.code if obj.model_id else ""
            data = {
                "provider": obj.provider,
                "model": model_code,
                "temperature": float(obj.temperature),
                "max_tokens": int(obj.max_tokens),
            }
        except (OperationalError, ProgrammingError, cls.DoesNotExist):
            # Table not migrated yet or no rows available: safe defaults
            data = {
                "provider": LLMProvider.OPENAI,
                "model": "gpt-4",
                "temperature": 0.7,
                "max_tokens": 1000,
            }
        cache.set(AI_ACTIVE_CONFIG_CACHE_KEY, data, 300)
        return data

    @classmethod
    async def async_get_active_config(cls) -> dict:
        cached = await sync_to_async(cache.get)(AI_ACTIVE_CONFIG_CACHE_KEY)
        if cached is not None:
            return cached
        try:
            obj = await cls.objects.filter(is_active=True).afirst()
            if not obj:
                obj = await cls.objects.order_by("-updated_at").afirst()
            if not obj:
                raise cls.DoesNotExist

            if obj.model_id:
                # В async‑контексте избегаем ленивого доступа к obj.model, т.к. он
                # выполняет синхронный ORM‑запрос и даёт SynchronousOnlyOperation.
                from api.ai.models import LLMModel  # type: ignore[import]

                model_code = (
                    await LLMModel.objects.filter(pk=obj.model_id)
                    .values_list("code", flat=True)
                    .afirst()
                    or ""
                )
            else:
                model_code = ""
            data = {
                "provider": obj.provider,
                "model": model_code,
                "temperature": float(obj.temperature),
                "max_tokens": int(obj.max_tokens),
            }
        except (OperationalError, ProgrammingError, cls.DoesNotExist):
            data = {
                "provider": LLMProvider.OPENAI,
                "model": "gpt-4",
                "temperature": 0.7,
                "max_tokens": 1000,
            }
        await sync_to_async(cache.set)(AI_ACTIVE_CONFIG_CACHE_KEY, data, 300)
        return data


class AIRequest(TimeStampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ai_requests",
    )
    task_type = models.CharField(max_length=64, choices=AITaskType.choices)
    provider = models.CharField(max_length=32)
    model = models.CharField(max_length=128, blank=True, default="")
    prompt_code = models.TextField(blank=True, default="")
    prompt_snapshot = models.TextField(blank=True, default="")
    request_payload = models.JSONField(blank=True, default=dict)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    duration_ms = models.PositiveIntegerField(null=True, blank=True)
    prompt_tokens = models.PositiveIntegerField(null=True, blank=True)
    completion_tokens = models.PositiveIntegerField(null=True, blank=True)
    total_tokens = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        verbose_name = "AI request"
        verbose_name_plural = "AI requests"
        ordering = ("-created_at",)

    def __str__(self) -> str:  # pragma: no cover
        return f"{self.task_type} ({self.provider}:{self.model}) #{self.pk}"


class AIResponse(TimeStampedModel):
    request = models.OneToOneField(
        AIRequest,
        on_delete=models.CASCADE,
        related_name="response",
    )
    status = models.CharField(max_length=16, choices=AIResponseStatus.choices)
    raw_response = models.JSONField(blank=True, default=dict)
    error_message = models.TextField(blank=True, default="")

    class Meta:
        verbose_name = "AI response"
        verbose_name_plural = "AI responses"
        ordering = ("-created_at",)

    def __str__(self) -> str:  # pragma: no cover
        return f"Response for request #{self.request_id} ({self.status})"
