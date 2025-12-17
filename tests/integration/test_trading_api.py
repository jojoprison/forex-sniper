from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from api.trading.models import Candle, SupportResistanceLevel


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def sample_candles(db):
    """Создать тестовые свечи."""
    now = timezone.now()
    candles = []
    for i in range(10):
        candles.append(
            Candle.objects.create(
                symbol="EURUSD",
                timestamp=now - timedelta(minutes=i),
                open=Decimal("1.08500") + Decimal(str(i * 0.0001)),
                high=Decimal("1.08600") + Decimal(str(i * 0.0001)),
                low=Decimal("1.08400") + Decimal(str(i * 0.0001)),
                close=Decimal("1.08550") + Decimal(str(i * 0.0001)),
                volume=1000 + i * 100,
            ),
        )
    return candles


@pytest.fixture
def sample_levels(db):
    """Создать тестовые уровни."""
    now = timezone.now()
    return [
        SupportResistanceLevel.objects.create(
            symbol="EURUSD",
            level_type="resistance",
            price=Decimal("1.09000"),
            formed_at=now - timedelta(hours=1),
        ),
        SupportResistanceLevel.objects.create(
            symbol="EURUSD",
            level_type="support",
            price=Decimal("1.08000"),
            formed_at=now - timedelta(hours=2),
        ),
    ]


@pytest.mark.django_db
class TestCandlesAPI:
    """Тесты REST API для свечей."""

    def test_list_candles(self, api_client, sample_candles) -> None:
        """Получить список свечей."""
        response = api_client.get("/api/v1/trading/candles/?symbol=EURUSD")
        assert response.status_code == status.HTTP_200_OK
        assert "results" in response.data

    def test_list_candles_requires_symbol(self, api_client, sample_candles) -> None:
        """Список свечей работает без symbol (но пустой)."""
        response = api_client.get("/api/v1/trading/candles/")
        assert response.status_code == status.HTTP_200_OK

    def test_list_candles_with_limit(self, api_client, sample_candles) -> None:
        """Ограничение количества свечей."""
        response = api_client.get(
            "/api/v1/trading/candles/?symbol=EURUSD&limit=5"
        )
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data["results"]) <= 5

    def test_retrieve_candle(self, api_client, sample_candles) -> None:
        """Получить одну свечу."""
        candle = sample_candles[0]
        response = api_client.get(f"/api/v1/trading/candles/{candle.id}/")
        assert response.status_code == status.HTTP_200_OK
        assert response.data["symbol"] == "EURUSD"

    def test_candle_not_found(self, api_client) -> None:
        """Свеча не найдена."""
        response = api_client.get("/api/v1/trading/candles/999999/")
        assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
class TestLevelsAPI:
    """Тесты REST API для уровней."""

    def test_list_levels(self, api_client, sample_levels) -> None:
        """Получить список уровней."""
        response = api_client.get("/api/v1/trading/levels/?symbol=EURUSD")
        assert response.status_code == status.HTTP_200_OK
        assert "results" in response.data

    def test_list_active_levels(self, api_client, sample_levels) -> None:
        """Получить только активные уровни."""
        response = api_client.get(
            "/api/v1/trading/levels/?symbol=EURUSD&is_active=true"
        )
        assert response.status_code == status.HTTP_200_OK
        for level in response.data["results"]:
            assert level["is_active"] is True

    def test_filter_by_level_type(self, api_client, sample_levels) -> None:
        """Фильтр по типу уровня."""
        response = api_client.get(
            "/api/v1/trading/levels/?symbol=EURUSD&level_type=resistance"
        )
        assert response.status_code == status.HTTP_200_OK
        for level in response.data["results"]:
            assert level["level_type"] == "resistance"

    def test_retrieve_level(self, api_client, sample_levels) -> None:
        """Получить один уровень."""
        level = sample_levels[0]
        response = api_client.get(f"/api/v1/trading/levels/{level.id}/")
        assert response.status_code == status.HTTP_200_OK


@pytest.mark.django_db
class TestSymbolsAPI:
    """Тесты REST API для символов."""

    def test_list_symbols_empty(self, api_client) -> None:
        """Пустой список символов."""
        response = api_client.get("/api/v1/trading/symbols/")
        assert response.status_code == status.HTTP_200_OK
        assert response.data == []

    def test_list_symbols_with_data(self, api_client, sample_candles) -> None:
        """Список символов с данными."""
        response = api_client.get("/api/v1/trading/symbols/")
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) > 0
        assert response.data[0]["symbol"] == "EURUSD"


@pytest.mark.django_db
class TestHealthAPI:
    """Тесты Health Check API."""

    def test_health_check(self, api_client) -> None:
        """Health check возвращает ok."""
        response = api_client.get("/api/v1/trading/health/check/")
        assert response.status_code == status.HTTP_200_OK
        assert response.data["status"] == "ok"
