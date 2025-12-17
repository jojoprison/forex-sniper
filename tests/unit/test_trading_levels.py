from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal
from unittest.mock import MagicMock

from api.trading.services.levels import (
    BREAKOUT_CONTINUATION_MINUTES,
    LOOKBACK_PERIODS,
    LevelService,
)


class TestLevelAlgorithm:
    """Тесты алгоритма уровней поддержки/сопротивления."""

    def _create_mock_candle(
        self,
        high: Decimal,
        low: Decimal,
        timestamp: datetime,
    ) -> MagicMock:
        """Создать mock свечи."""
        candle = MagicMock()
        candle.high = high
        candle.low = low
        candle.timestamp = timestamp
        return candle

    def test_find_resistance_level(self) -> None:
        """Найти уровень сопротивления."""
        base_time = datetime.now()
        candles = []

        for i in range(LOOKBACK_PERIODS * 2 + 1):
            if i == LOOKBACK_PERIODS:
                high = Decimal("1.10000")
            else:
                high = Decimal("1.08000")

            candles.append(
                self._create_mock_candle(
                    high=high,
                    low=Decimal("1.07000"),
                    timestamp=base_time + timedelta(minutes=i),
                ),
            )

        levels = LevelService.find_resistance_levels(candles)

        assert len(levels) == 1
        assert levels[0][1] == Decimal("1.10000")

    def test_find_support_level(self) -> None:
        """Найти уровень поддержки."""
        base_time = datetime.now()
        candles = []

        for i in range(LOOKBACK_PERIODS * 2 + 1):
            if i == LOOKBACK_PERIODS:
                low = Decimal("1.05000")
            else:
                low = Decimal("1.07000")

            candles.append(
                self._create_mock_candle(
                    high=Decimal("1.09000"),
                    low=low,
                    timestamp=base_time + timedelta(minutes=i),
                ),
            )

        levels = LevelService.find_support_levels(candles)

        assert len(levels) == 1
        assert levels[0][1] == Decimal("1.05000")

    def test_no_resistance_if_not_highest(self) -> None:
        """Нет уровня если не максимум."""
        base_time = datetime.now()
        candles = []

        for i in range(LOOKBACK_PERIODS * 2 + 1):
            candles.append(
                self._create_mock_candle(
                    high=Decimal("1.08000"),
                    low=Decimal("1.07000"),
                    timestamp=base_time + timedelta(minutes=i),
                ),
            )

        levels = LevelService.find_resistance_levels(candles)

        assert len(levels) == 0

    def test_no_support_if_not_lowest(self) -> None:
        """Нет уровня если не минимум."""
        base_time = datetime.now()
        candles = []

        for i in range(LOOKBACK_PERIODS * 2 + 1):
            candles.append(
                self._create_mock_candle(
                    high=Decimal("1.09000"),
                    low=Decimal("1.07000"),
                    timestamp=base_time + timedelta(minutes=i),
                ),
            )

        levels = LevelService.find_support_levels(candles)

        assert len(levels) == 0

    def test_multiple_resistance_levels(self) -> None:
        """Несколько уровней сопротивления."""
        base_time = datetime.now()
        candles = []

        num_candles = LOOKBACK_PERIODS * 4 + 2

        for i in range(num_candles):
            if i == LOOKBACK_PERIODS:
                high = Decimal("1.10000")
            elif i == LOOKBACK_PERIODS * 3:
                high = Decimal("1.11000")
            else:
                high = Decimal("1.08000")

            candles.append(
                self._create_mock_candle(
                    high=high,
                    low=Decimal("1.07000"),
                    timestamp=base_time + timedelta(minutes=i),
                ),
            )

        levels = LevelService.find_resistance_levels(candles)

        assert len(levels) == 2

    def test_lookback_periods_constant(self) -> None:
        """Проверка константы lookback."""
        assert LOOKBACK_PERIODS == 60

    def test_breakout_continuation_constant(self) -> None:
        """Проверка константы продолжения после пробоя."""
        assert BREAKOUT_CONTINUATION_MINUTES == 30
