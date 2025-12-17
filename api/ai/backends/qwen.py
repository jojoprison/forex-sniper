from __future__ import annotations

from openai import AsyncOpenAI


class QwenBackend:
    def __init__(self, api_key: str, model: str = "qwen-turbo") -> None:
        self.client = AsyncOpenAI(
            api_key=api_key,
            base_url="https://dashscope-intl.aliyuncs.com/compatible-mode/v1",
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
        msg = "Embedding API for Qwen is not supported in this backend. Use a dedicated embedding model."
        raise NotImplementedError(
            msg,
        )
