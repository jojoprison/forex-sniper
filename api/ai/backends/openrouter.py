from __future__ import annotations

from typing import Any

from openai import AsyncOpenAI


class OpenRouterBackend:
    def __init__(
        self,
        api_key: str,
        model: str = "google/gemini-2.5-flash-image",
    ) -> None:
        self.client = AsyncOpenAI(
            api_key=api_key,
            base_url="https://openrouter.ai/api/v1",
        )
        self.model = model

    async def complete(self, prompt: str, **kwargs) -> str:
        messages = [{"role": "user", "content": prompt}]
        if "system" in kwargs:
            messages.insert(
                0,
                {"role": "system", "content": kwargs.pop("system")},
            )
        params = {"model": self.model, "messages": messages}
        if "temperature" in kwargs:
            params["temperature"] = float(kwargs["temperature"])
        if "max_tokens" in kwargs:
            params["max_tokens"] = int(kwargs["max_tokens"])
        resp = await self.client.chat.completions.create(**params)
        return resp.choices[0].message.content or ""

    async def embed(self, text: str) -> list[float]:  # pragma: no cover
        msg = "OpenRouter embeddings are not supported"
        raise NotImplementedError(msg)

    async def generate_image_from_image(
        self,
        prompt: str,
        image_data_url: str,
        **kwargs: Any,
    ) -> dict[str, Any]:
        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": image_data_url}},
                ],
            },
        ]
        params: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            # Для image-моделей OpenRouter используем совместимые модальности.
            "modalities": ["image", "text"],
        }
        params.update(kwargs)
        resp = await self.client.chat.completions.create(**params)
        if hasattr(resp, "model_dump"):
            return resp.model_dump()
        if hasattr(resp, "to_dict"):
            return resp.to_dict()  # type: ignore[no-any-return]
        return resp  # type: ignore[no-any-return]
