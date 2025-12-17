from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Literal
from uuid import uuid4

from pydantic import BaseModel, Field

if TYPE_CHECKING:
    from decimal import Decimal


class BaseEvent(BaseModel):
    """Базовое событие с трейсингом."""

    event_id: str = Field(default_factory=lambda: str(uuid4()))
    correlation_id: str | None = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    source: str = "unknown"

    model_config = {"frozen": False}


class CandleReceived(BaseEvent):
    """Событие: получена новая свеча."""

    source: str = "ctrader"
    symbol: str
    candle_timestamp: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int


class LevelUpdated(BaseEvent):
    """Событие: обновление уровня поддержки/сопротивления."""

    source: str = "level_service"
    symbol: str
    level_id: int | None = None
    level_type: Literal["support", "resistance"]
    price: Decimal
    is_active: bool
    action: Literal["created", "broken", "deactivated"]
