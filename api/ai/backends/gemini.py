from __future__ import annotations

from typing import List, Optional


class GeminiBackend:
    def __init__(self, api_key: str, model: Optional[str] = None, **kwargs) -> None:
        import google.generativeai as genai  # lazy import

        genai.configure(api_key=api_key)
        self.client = genai
        self.model_name = model or "gemini-pro"
        self.kwargs = kwargs
        self.model = self.client.GenerativeModel(self.model_name)

    async def complete(self, prompt: str, **kwargs) -> str:
        params = {**self.kwargs}
        params.update(kwargs)
        resp = await self.model.generate_content_async(prompt, **params)
        return getattr(resp, "text", "") or ""

    async def embed(self, text: str) -> List[float]:  # pragma: no cover
        raise NotImplementedError("Gemini embeddings are not supported yet")
