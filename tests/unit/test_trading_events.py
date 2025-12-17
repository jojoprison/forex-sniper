from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from api.trading.events.types import BaseEvent, CandleReceived, LevelUpdated


class TestEventTypes:
    """Тесты для типов событий."""

    def test_base_event_has_id(self) -> None:
        """BaseEvent имеет уникальный ID."""
        event = BaseEvent()
        assert event.event_id is not None
        assert len(event.event_id) == 36

    def test_base_event_has_timestamp(self) -> None:
        """BaseEvent имеет timestamp."""
        event = BaseEvent()
        assert event.timestamp is not None

    def test_base_event_unique_ids(self) -> None:
        """Каждое событие имеет уникальный ID."""
        event1 = BaseEvent()
        event2 = BaseEvent()
        assert event1.event_id != event2.event_id

    def test_candle_received_event(self) -> None:
        """Событие CandleReceived."""
        event = CandleReceived(
            symbol="EURUSD",
            candle_timestamp=datetime.now(),
            open=Decimal("1.08500"),
            high=Decimal("1.08600"),
            low=Decimal("1.08400"),
            close=Decimal("1.08550"),
            volume=1000,
        )
        assert event.symbol == "EURUSD"
        assert event.source == "ctrader"
        assert event.volume == 1000

    def test_candle_received_with_correlation(self) -> None:
        """CandleReceived с correlation_id."""
        event = CandleReceived(
            correlation_id="test-corr-123",
            symbol="USDJPY",
            candle_timestamp=datetime.now(),
            open=Decimal("149.500"),
            high=Decimal("149.600"),
            low=Decimal("149.400"),
            close=Decimal("149.550"),
            volume=500,
        )
        assert event.correlation_id == "test-corr-123"

    def test_level_updated_created(self) -> None:
        """Событие LevelUpdated - создание."""
        event = LevelUpdated(
            symbol="EURUSD",
            level_id=1,
            level_type="resistance",
            price=Decimal("1.09000"),
            is_active=True,
            action="created",
        )
        assert event.action == "created"
        assert event.is_active is True
        assert event.source == "level_service"

    def test_level_updated_broken(self) -> None:
        """Событие LevelUpdated - пробой."""
        event = LevelUpdated(
            symbol="EURUSD",
            level_id=1,
            level_type="resistance",
            price=Decimal("1.09000"),
            is_active=True,
            action="broken",
        )
        assert event.action == "broken"

    def test_level_updated_deactivated(self) -> None:
        """Событие LevelUpdated - деактивация."""
        event = LevelUpdated(
            symbol="EURUSD",
            level_id=1,
            level_type="support",
            price=Decimal("1.08000"),
            is_active=False,
            action="deactivated",
        )
        assert event.action == "deactivated"
        assert event.is_active is False

    def test_event_serialization(self) -> None:
        """Сериализация события в JSON."""
        event = CandleReceived(
            symbol="EURUSD",
            candle_timestamp=datetime.now(),
            open=Decimal("1.08500"),
            high=Decimal("1.08600"),
            low=Decimal("1.08400"),
            close=Decimal("1.08550"),
            volume=1000,
        )
        data = event.model_dump(mode="json")

        assert "event_id" in data
        assert "symbol" in data
        assert data["symbol"] == "EURUSD"
        assert data["volume"] == 1000
