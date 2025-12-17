from __future__ import annotations

from django.db import models


class TimeStampedModel(models.Model):
    """Абстрактная модель с полями created_at/updated_at.

    Используй как базовый класс для сущностей, которым нужны стандартные
    временные метки. Не содержит бизнес-логики, только инфраструктура.
    """

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
