from __future__ import annotations

from django.db import models


class AITaskType(models.TextChoices):
    CREATOR_REMOVE_BACKGROUND = (
        "creator_studio.remove_background",
        "Creator Studio / Remove background",
    )
    CREATOR_OUTFIT_TRYON = (
        "creator_studio.outfit_tryon",
        "Creator Studio / Outfit try-on",
    )


class AIResponseStatus(models.TextChoices):
    SUCCESS = "success", "Успех"
    ERROR = "error", "Ошибка"
    TIMEOUT = "timeout", "Таймаут"
