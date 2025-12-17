from __future__ import annotations

from django.db import models

from api.common.models import TimeStampedModel


class Candle(TimeStampedModel):
    """OHLCV данные свечи."""

    symbol = models.CharField(
        "Символ",
        max_length=10,
        db_index=True,
        help_text="Валютная пара (EURUSD, USDJPY)",
    )
    timestamp = models.DateTimeField(
        "Время", db_index=True, help_text="Время открытия свечи"
    )
    open = models.DecimalField(
        "Открытие", max_digits=12, decimal_places=5, help_text="Цена открытия"
    )
    high = models.DecimalField(
        "Максимум",
        max_digits=12,
        decimal_places=5,
        help_text="Максимальная цена",
    )
    low = models.DecimalField(
        "Минимум", max_digits=12, decimal_places=5, help_text="Минимальная цена"
    )
    close = models.DecimalField(
        "Закрытие", max_digits=12, decimal_places=5, help_text="Цена закрытия"
    )
    volume = models.PositiveIntegerField("Объём", help_text="Объём торгов")

    class Meta:
        verbose_name = "Свеча"
        verbose_name_plural = "Свечи"
        unique_together = ("symbol", "timestamp")
        ordering = ["-timestamp"]
        indexes = [
            models.Index(fields=["symbol", "timestamp"]),
            models.Index(fields=["symbol", "-timestamp"]),
        ]

    def __str__(self) -> str:
        return f"{self.symbol} {self.timestamp}"


class SupportResistanceLevel(TimeStampedModel):
    """Уровень поддержки или сопротивления."""

    class LevelType(models.TextChoices):
        SUPPORT = "support", "Поддержка"
        RESISTANCE = "resistance", "Сопротивление"

    symbol = models.CharField(
        "Символ", max_length=10, db_index=True, help_text="Валютная пара"
    )
    level_type = models.CharField(
        "Тип уровня",
        max_length=16,
        choices=LevelType.choices,
        help_text="Поддержка или сопротивление",
    )
    price = models.DecimalField(
        "Цена", max_digits=12, decimal_places=5, help_text="Цена уровня"
    )
    formed_at = models.DateTimeField(
        "Сформирован", help_text="Когда уровень был создан"
    )
    broken_at = models.DateTimeField(
        "Пробит", null=True, blank=True, help_text="Когда цена пробила уровень"
    )
    is_active = models.BooleanField(
        "Активен",
        default=True,
        db_index=True,
        help_text="Уровень ещё действует",
    )
    source_candle = models.ForeignKey(
        Candle,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="levels",
        verbose_name="Исходная свеча",
        help_text="Свеча, на основе которой построен уровень",
    )

    class Meta:
        verbose_name = "Уровень"
        verbose_name_plural = "Уровни"
        ordering = ["-formed_at"]
        indexes = [
            models.Index(fields=["symbol", "is_active"]),
            models.Index(fields=["symbol", "level_type", "is_active"]),
        ]

    def __str__(self) -> str:
        status = "active" if self.is_active else "inactive"
        return f"{self.symbol} {self.level_type} @ {self.price} ({status})"


class EventLog(models.Model):
    """Лог событий для персистентности и отладки."""

    event_id = models.CharField(
        "ID события",
        max_length=36,
        unique=True,
        db_index=True,
        help_text="Уникальный идентификатор",
    )
    correlation_id = models.CharField(
        "ID корреляции",
        max_length=36,
        null=True,
        blank=True,
        db_index=True,
        help_text="Для связи событий",
    )
    event_type = models.CharField(
        "Тип события",
        max_length=64,
        db_index=True,
        help_text="candle_received, level_updated",
    )
    source = models.CharField(
        "Источник",
        max_length=64,
        default="unknown",
        help_text="Откуда пришло событие",
    )
    payload = models.JSONField("Данные", help_text="JSON с полезной нагрузкой")
    created_at = models.DateTimeField(
        "Создано", auto_now_add=True, db_index=True
    )

    class Meta:
        verbose_name = "Событие"
        verbose_name_plural = "События"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["event_type", "created_at"]),
            models.Index(fields=["correlation_id", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.event_type} ({self.event_id[:8]})"
