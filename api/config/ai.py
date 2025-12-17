from __future__ import annotations

"""AI / LLM configuration.

По аналогии с EMAIL_BACKEND, AUTHENTICATION_BACKENDS — используем dotted paths.
Backends загружаются через django.utils.module_loading.import_string.

Здесь задаются карты провайдеров, их дефолтные модели и имена переменных окружения
с API-ключами. Код в api.ai.backends и api.ai.utils читает эти словари и использует
их как единственный источник правды для LLM‑конфига.
"""

# LLM Backends Configuration
# Maps short alias names to dotted paths of backend classes.
# This allows easy extensibility and swapping of implementations.
AI_LLM_BACKENDS: dict[str, str] = {
    "openai": "api.ai.backends.openai.OpenAIBackend",
    "openrouter": "api.ai.backends.openrouter.OpenRouterBackend",
    "qwen": "api.ai.backends.qwen.QwenBackend",
    "gemini": "api.ai.backends.gemini.GeminiBackend",
}

# Default Models Configuration
# Maps provider names to their default model identifiers.
AI_LLM_DEFAULT_MODELS: dict[str, str] = {
    "openai": "gpt-4o",
    "gemini": "gemini-pro",
    "qwen": "qwen-turbo",
    "openrouter": "google/gemini-2.5-flash-image",
}

# Environment Variable Keys Configuration
# Maps provider names to the environment variable name that holds their API key.
AI_LLM_ENV_KEYS: dict[str, str] = {
    "openai": "OPENAI_API_KEY",
    "gemini": "GEMINI_API_KEY",
    "qwen": "DASHSCOPE_API_KEY",
    "openrouter": "OPENROUTER_API_KEY",
}
