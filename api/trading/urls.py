from __future__ import annotations

from rest_framework.routers import DefaultRouter

from api.trading.views import (
    CandleViewSet,
    HealthViewSet,
    LevelViewSet,
    SymbolViewSet,
)

router = DefaultRouter()
router.register(r"candles", CandleViewSet, basename="candles")
router.register(r"levels", LevelViewSet, basename="levels")
router.register(r"symbols", SymbolViewSet, basename="symbols")
router.register(r"health", HealthViewSet, basename="health")

urlpatterns = router.urls
