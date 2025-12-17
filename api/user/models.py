from __future__ import annotations

from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    # Переопределяем username - для TG бота уникальность не нужна,
    # достаточно уникального telegram_id
    username = models.CharField(max_length=150, blank=True, default="")

    avatar = models.ImageField(upload_to="avatars/", blank=True, null=True)
    telegram_id = models.BigIntegerField(blank=True, null=True, unique=True)
    phone = models.CharField(max_length=32, blank=True, null=True, unique=True)
    is_premium = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True, null=True)
    is_registered = models.BooleanField(blank=True, null=True, default=None)
