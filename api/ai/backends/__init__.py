from __future__ import annotations

from typing import Dict, List, Protocol, Type, runtime_checkable

from django.utils.module_loading import import_string

from api.config.ai import AI_LLM_BACKENDS


@runtime_checkable
class LLMBackend(Protocol):
    """Protocol для всех LLM backends.
    Каждый backend должен реализовать async методы complete() и embed().
    """

    async def complete(self, prompt: str, **kwargs) -> str:
        """Генерация текста по промпту."""
        ...

    async def embed(self, text: str) -> list[float]:
        """Генерация embedding вектора для текста."""
        ...


def get_backends_map() -> dict[str, str]:
    """Карта алиасов провайдеров -> dotted path backend-класса.

    Базовые значения берём из api.config.ai.AI_LLM_BACKENDS.
    Все ключи нормализуем к нижнему регистру.
    """
    return {str(k).lower(): str(v) for k, v in AI_LLM_BACKENDS.items()}


def get_backend_class(name: str) -> type[LLMBackend]:
    """Возвращает класс backend'а по имени.
    Использует Django-идиоматичный import_string для загрузки по dotted path.
    """
    name_lower = (name or "").lower()
    mapping = get_backends_map()
    path = mapping.get(name_lower)
    if not path:
        available = ", ".join(sorted(mapping.keys()))
        msg = f"Unknown LLM backend '{name}'. Available: {available}"
        raise ValueError(
            msg,
        )
    return import_string(path)
