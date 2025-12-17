from __future__ import annotations

import inspect
import logging
from typing import TYPE_CHECKING, Any

from .backends import get_backend_class

if TYPE_CHECKING:
    from .config import LLMConfig

logger = logging.getLogger(__name__)


class LLMService:
    """Фасад над несколькими LLM backend'ами.
    Выбирает backend по имени и выполняет async-вызовы с объединёнными параметрами.
    """

    def __init__(self, config: LLMConfig) -> None:
        self.config = config
        provider_class = get_backend_class(config.provider)
        self.provider = self._create_provider_instance(provider_class, config)
        logger.info("Initialized LLM service with provider %s", config.provider)

    def _create_provider_instance(
        self,
        provider_class: type[Any],
        config: LLMConfig,
    ) -> Any:
        init_signature = inspect.signature(provider_class.__init__)
        init_params = init_signature.parameters

        cfg: dict[str, Any] = config.model_dump()
        filtered: dict[str, Any] = {
            k: v for k, v in cfg.items() if k in init_params and k != "provider"
        }
        additional: dict[str, Any] = cfg.get("additional_config", {})
        for k, v in additional.items():
            if k in init_params:
                filtered[k] = v

        return provider_class(**filtered)  # type: ignore[arg-type]

    async def generate_text(self, prompt: str, **kwargs: Any) -> str:
        merged: dict[str, Any] = {}
        if self.config.temperature is not None:
            merged["temperature"] = self.config.temperature
        if self.config.max_tokens is not None:
            merged["max_tokens"] = self.config.max_tokens
        merged.update(self.config.additional_config)
        merged.update(kwargs)
        return await self.provider.complete(prompt, **merged)

    async def generate_image_from_image(
        self,
        prompt: str,
        image_data_url: str,
        **kwargs: Any,
    ) -> dict[str, Any]:
        if not hasattr(self.provider, "generate_image_from_image"):
            msg = (
                "Current LLM provider does not support image generation from image. "
                "Use a provider with image capabilities (e.g. OpenRouter)."
            )
            raise NotImplementedError(msg)

        merged: dict[str, Any] = {}
        merged.update(self.config.additional_config)
        merged.update(kwargs)
        # type: ignore[attr-defined]
        return await self.provider.generate_image_from_image(
            prompt,
            image_data_url,
            **merged,
        )

    async def generate_embedding(self, text: str) -> list[float]:
        return await self.provider.embed(text)
