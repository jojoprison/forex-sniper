from __future__ import annotations

import django
import os
from celery import Celery

from api.config import celery as config

# Django init for ORM/settings access in tasks
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "api.config.settings")
django.setup()

# Minimal Celery bootstrap: load config object and autodiscover tasks
app = Celery("main")
app.config_from_object(config)
app.autodiscover_tasks()
