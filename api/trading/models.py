from __future__ import annotations

from django.db import models

from api.common.models import TimeStampedModel


class Candle(TimeStampedModel):
    """OHLCV данные свечи."""

    symbol = models.CharField(max_length=10, db_index=True)
    timestamp = models.DateTimeField(db_index=True)
    open = models.DecimalField(max_digits=12, decimal_places=5)
    high = models.DecimalField(max_digits=12, decimal_places=5)
    low = models.DecimalField(max_digits=12, decimal_places=5)
    close = models.DecimalField(max_digits=12, decimal_places=5)
    volume = models.PositiveIntegerField()

    class Meta:
        verbose_name = "Candle"
        verbose_name_plural = "Candles"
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
        SUPPORT = "support", "Support"
        RESISTANCE = "resistance", "Resistance"

    symbol = models.CharField(max_length=10, db_index=True)
    level_type = models.CharField(max_length=16, choices=LevelType.choices)
    price = models.DecimalField(max_digits=12, decimal_places=5)
    formed_at = models.DateTimeField()
    broken_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    source_candle = models.ForeignKey(
        Candle,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="levels",
    )

    class Meta:
        verbose_name = "Support/Resistance Level"
        verbose_name_plural = "Support/Resistance Levels"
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

    event_id = models.CharField(max_length=36, unique=True, db_index=True)
    correlation_id = models.CharField(max_length=36, null=True, blank=True, db_index=True)
    event_type = models.CharField(max_length=64, db_index=True)
    source = models.CharField(max_length=64, default="unknown")
    payload = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "Event Log"
        verbose_name_plural = "Event Logs"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["event_type", "created_at"]),
            models.Index(fields=["correlation_id", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.event_type} ({self.event_id[:8]})"
