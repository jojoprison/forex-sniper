"""Trading module constants."""

from __future__ import annotations

SUPPORTED_SYMBOLS: tuple[str, ...] = (
    "EURUSD",
    "GBPUSD",
    "AUDUSD",
    "NZDUSD",
    "USDJPY",
    "USDCAD",
    "USDCHF",
)

# Base prices for mock data generation
BASE_PRICES: dict[str, str] = {
    "EURUSD": "1.08500",
    "GBPUSD": "1.26500",
    "AUDUSD": "0.62500",
    "NZDUSD": "0.56500",
    "USDJPY": "149.500",
    "USDCAD": "1.43500",
    "USDCHF": "0.90500",
}
