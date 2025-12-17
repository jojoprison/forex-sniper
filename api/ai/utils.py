from __future__ import annotations

import os
from typing import Dict

from api.config.ai import AI_LLM_DEFAULT_MODELS, AI_LLM_ENV_KEYS
from .config import LLMConfig
from .models import LLMProviderConfig
from .service import LLMService


def _get_default_models() -> Dict[str, str]:
    """Возвращает карту провайдер -> модель по умолчанию.

    Все ключи нормализуем к нижнему регистру.
    """

    return {str(k).lower(): str(v) for k, v in AI_LLM_DEFAULT_MODELS.items()}


def _get_env_keys() -> Dict[str, str]:
    """Возвращает карту провайдер -> имя env‑переменной с API‑ключом.

    Все ключи нормализуем к нижнему регистру.
    """

    return {str(k).lower(): str(v) for k, v in AI_LLM_ENV_KEYS.items()}


def _build_service_from_config(cfg: dict) -> LLMService:
    # Нормализуем провайдера и берём общую карту переменных окружения
    provider = (cfg.get("provider") or "").lower()
    env_keys = _get_env_keys()

    # Сначала пробуем провайдера из конфига
    api_key_name = env_keys.get(provider or "")
    api_key = os.getenv(api_key_name or "", "") if api_key_name else ""

    # Если ключа нет — ищем первый доступный провайдер с ключом
    if not api_key:
        for p, key_name in env_keys.items():
            k = os.getenv(key_name, "").strip()
            if k:
                provider = p
                api_key = k
                break

    if not api_key or not provider:
        raise ValueError("No API key configured for any supported LLM provider")

    default_models = _get_default_models()
    model = cfg.get("model") or default_models.get(provider, "")

    llm_cfg = LLMConfig(
        provider=provider,
        api_key=api_key,
        model=model,
        temperature=float(cfg.get("temperature", 0.7)),
        max_tokens=int(cfg.get("max_tokens", 1000)),
    )
    return LLMService(llm_cfg)


def get_llm_service() -> LLMService:
    """Синхронная фабрика для использования в Celery, админке и т.п."""
    cfg = LLMProviderConfig.get_active_config()
    return _build_service_from_config(cfg)


async def async_get_llm_service() -> LLMService:
    """Асинхронная фабрика для использования в ботах и async-вьюхах."""
    cfg = await LLMProviderConfig.async_get_active_config()
    return _build_service_from_config(cfg)
