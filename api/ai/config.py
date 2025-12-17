from __future__ import annotations

from typing import Any, Dict, Optional

from pydantic import BaseModel, Field


class LLMConfig(BaseModel):
    provider: str
    api_key: str
    model: Optional[str] = None
    temperature: float = 0.7
    max_tokens: int = 1000
    additional_config: Dict[str, Any] = Field(default_factory=dict)

    class Config:
        arbitrary_types_allowed = True
