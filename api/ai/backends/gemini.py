from __future__ import annotations


class GeminiBackend:
    def __init__(
        self,
        api_key: str,
        model: str | None = None,
        **kwargs,
    ) -> None:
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

    async def embed(self, text: str) -> list[float]:  # pragma: no cover
        msg = "Gemini embeddings are not supported yet"
        raise NotImplementedError(msg)
