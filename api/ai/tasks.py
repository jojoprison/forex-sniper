from __future__ import annotations

from celery import shared_task

from .models import LLMProviderConfig


# TODO нужно ли хранить в кеше хз подумать вообещ?
@shared_task(name="api.ai.tasks.sync_llm_config_with_cache")
def sync_llm_config_with_cache() -> bool:
    """Refresh active LLM config cache.

    Safe to call periodically; it will either pull the active config from DB
    or store defaults in cache if DB is not ready yet.
    """
    LLMProviderConfig.get_active_config()
    return True
