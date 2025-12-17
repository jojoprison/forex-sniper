from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from api.trading.models import Candle, EventLog, SupportResistanceLevel


@pytest.mark.django_db
class TestCandleModel:
    """Тесты для модели Candle."""

    def test_create_candle(self) -> None:
        """Создание свечи."""
        candle = Candle.objects.create(
            symbol="EURUSD",
            timestamp=timezone.now(),
            open=Decimal("1.08500"),
            high=Decimal("1.08600"),
            low=Decimal("1.08400"),
            close=Decimal("1.08550"),
            volume=1000,
        )
        assert candle.id is not None
        assert candle.symbol == "EURUSD"
        assert candle.volume == 1000

    def test_candle_str(self) -> None:
        """Строковое представление свечи."""
        ts = timezone.now()
        candle = Candle.objects.create(
            symbol="USDJPY",
            timestamp=ts,
            open=Decimal("149.500"),
            high=Decimal("149.600"),
            low=Decimal("149.400"),
            close=Decimal("149.550"),
            volume=500,
        )
        assert "USDJPY" in str(candle)

    def test_candle_unique_together(self) -> None:
        """Уникальность по symbol + timestamp."""
        ts = timezone.now()
        Candle.objects.create(
            symbol="EURUSD",
            timestamp=ts,
            open=Decimal("1.08500"),
            high=Decimal("1.08600"),
            low=Decimal("1.08400"),
            close=Decimal("1.08550"),
            volume=1000,
        )
        with pytest.raises(Exception):
            Candle.objects.create(
                symbol="EURUSD",
                timestamp=ts,
                open=Decimal("1.08600"),
                high=Decimal("1.08700"),
                low=Decimal("1.08500"),
                close=Decimal("1.08650"),
                volume=2000,
            )


@pytest.mark.django_db
class TestSupportResistanceLevelModel:
    """Тесты для модели SupportResistanceLevel."""

    def test_create_resistance_level(self) -> None:
        """Создание уровня сопротивления."""
        level = SupportResistanceLevel.objects.create(
            symbol="EURUSD",
            level_type="resistance",
            price=Decimal("1.09000"),
            formed_at=timezone.now(),
        )
        assert level.id is not None
        assert level.level_type == "resistance"
        assert level.is_active is True

    def test_create_support_level(self) -> None:
        """Создание уровня поддержки."""
        level = SupportResistanceLevel.objects.create(
            symbol="EURUSD",
            level_type="support",
            price=Decimal("1.08000"),
            formed_at=timezone.now(),
        )
        assert level.level_type == "support"

    def test_level_broken(self) -> None:
        """Пробитый уровень."""
        level = SupportResistanceLevel.objects.create(
            symbol="EURUSD",
            level_type="resistance",
            price=Decimal("1.09000"),
            formed_at=timezone.now() - timedelta(hours=1),
            broken_at=timezone.now(),
        )
        assert level.broken_at is not None

    def test_level_str(self) -> None:
        """Строковое представление уровня."""
        level = SupportResistanceLevel.objects.create(
            symbol="EURUSD",
            level_type="resistance",
            price=Decimal("1.09000"),
            formed_at=timezone.now(),
        )
        assert "EURUSD" in str(level)
        assert "resistance" in str(level)
        assert "active" in str(level)


@pytest.mark.django_db
class TestEventLogModel:
    """Тесты для модели EventLog."""

    def test_create_event_log(self) -> None:
        """Создание лога события."""
        event = EventLog.objects.create(
            event_id="test-event-123",
            event_type="CandleReceived",
            source="ctrader",
            payload={"symbol": "EURUSD", "close": "1.08500"},
        )
        assert event.id is not None
        assert event.event_type == "CandleReceived"

    def test_event_with_correlation_id(self) -> None:
        """Событие с correlation_id."""
        event = EventLog.objects.create(
            event_id="test-event-456",
            correlation_id="corr-123",
            event_type="LevelUpdated",
            source="level_service",
            payload={"action": "created"},
        )
        assert event.correlation_id == "corr-123"

    def test_event_str(self) -> None:
        """Строковое представление события."""
        event = EventLog.objects.create(
            event_id="abcd1234-5678-9012",
            event_type="CandleReceived",
            source="ctrader",
            payload={},
        )
        assert "CandleReceived" in str(event)
        assert "abcd1234" in str(event)
