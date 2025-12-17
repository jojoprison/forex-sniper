from __future__ import annotations

from openai import AsyncOpenAI


class OpenAIBackend:
    def __init__(
        self,
        api_key: str,
        model: str | None = None,
        organization: str | None = None,
        **kwargs,
    ) -> None:
        self.api_key = api_key
        self.model = model or "gpt-4o"
        self.organization = organization
        self.kwargs = kwargs
        self.client = AsyncOpenAI(
            api_key=self.api_key,
            organization=self.organization,
        )

    async def complete(self, prompt: str, **kwargs) -> str:
        params = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            **self.kwargs,
        }
        params.update(kwargs)
        resp = await self.client.chat.completions.create(**params)
        return resp.choices[0].message.content or ""

    async def embed(self, text: str) -> list[float]:
        resp = await self.client.embeddings.create(
            model="text-embedding-3-small",
            input=text,
        )
        return list(resp.data[0].embedding)
