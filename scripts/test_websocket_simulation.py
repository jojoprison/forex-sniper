#!/usr/bin/env python
"""Скрипт для тестирования WebSocket с симуляцией свечей и уровней.

Запуск:
    source .venv/bin/activate
    python scripts/test_websocket_simulation.py
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

import django

# Setup Django
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "api.config.settings")
django.setup()

from api.trading.constants import BASE_PRICES, SUPPORTED_SYMBOLS
from api.trading.events.handlers import handle_candle_received
from api.trading.events.publisher import event_publisher
from api.trading.events.types import CandleReceived, LevelUpdated


async def simulate_candle(symbol: str, close_price: Decimal) -> None:
    """Симулировать получение свечи."""
    base = Decimal(BASE_PRICES.get(symbol, "1.0"))
    volatility = Decimal("0.05") if "JPY" in symbol else Decimal("0.0005")
    
    event = CandleReceived(
        correlation_id=str(uuid4()),
        symbol=symbol,
        candle_timestamp=datetime.now(UTC),
        open=close_price - volatility,
        high=close_price + volatility,
        low=close_price - volatility * 2,
        close=close_price,
        volume=1000,
    )
    
    print(f"📊 Отправляю свечу {symbol}: close={close_price}")
    await handle_candle_received(event)
    print(f"✅ Свеча {symbol} обработана")


async def simulate_level_created(symbol: str, level_type: str, price: Decimal) -> None:
    """Симулировать создание уровня."""
    event = LevelUpdated(
        symbol=symbol,
        level_id=99999,  # Фейковый ID
        level_type=level_type,
        price=price,
        is_active=True,
        action="created",
    )
    
    channel = f"trading_{symbol.upper()}"
    print(f"📈 Создаю уровень {level_type} для {symbol}: price={price}")
    await event_publisher.publish(channel, event, persist=False)
    print(f"✅ Уровень создан")


async def simulate_level_broken(symbol: str, level_type: str, price: Decimal) -> None:
    """Симулировать пробитие уровня."""
    event = LevelUpdated(
        symbol=symbol,
        level_id=99998,  # Фейковый ID
        level_type=level_type,
        price=price,
        is_active=True,
        action="broken",
    )
    
    channel = f"trading_{symbol.upper()}"
    print(f"💥 Пробиваю уровень {level_type} для {symbol}: price={price}")
    await event_publisher.publish(channel, event, persist=False)
    print(f"✅ Уровень пробит")


async def main() -> None:
    """Главная функция симуляции."""
    print("=" * 60)
    print("🚀 ТЕСТ WEBSOCKET СИМУЛЯЦИИ")
    print("=" * 60)
    print("\n⚠️  Подключись к WebSocket перед запуском:")
    print("   ws://localhost:8017/ws/trading/")
    print("\nНажми Enter когда будешь готов...")
    input()
    
    print("\n" + "=" * 60)
    print("1️⃣  ТЕСТ: Свечи для разных пар")
    print("=" * 60)
    
    # Симулируем свечи для нескольких пар
    test_pairs = ["EURUSD", "GBPUSD", "USDJPY"]
    for symbol in test_pairs:
        base = Decimal(BASE_PRICES.get(symbol, "1.0"))
        await simulate_candle(symbol, base)
        await asyncio.sleep(1)
    
    print("\n" + "=" * 60)
    print("2️⃣  ТЕСТ: Создание уровней")
    print("=" * 60)
    
    # Создаём уровни
    await simulate_level_created("EURUSD", "resistance", Decimal("1.09000"))
    await asyncio.sleep(1)
    await simulate_level_created("GBPUSD", "support", Decimal("1.26000"))
    await asyncio.sleep(1)
    await simulate_level_created("USDJPY", "resistance", Decimal("150.000"))
    await asyncio.sleep(1)
    
    print("\n" + "=" * 60)
    print("3️⃣  ТЕСТ: Пробитие уровней")
    print("=" * 60)
    
    # Пробиваем уровни
    await simulate_level_broken("EURUSD", "resistance", Decimal("1.09000"))
    await asyncio.sleep(1)
    await simulate_level_broken("USDJPY", "support", Decimal("148.500"))
    await asyncio.sleep(1)
    
    print("\n" + "=" * 60)
    print("4️⃣  ТЕСТ: Быстрая серия свечей")
    print("=" * 60)
    
    # Быстрая серия свечей для проверки нагрузки
    for i in range(3):
        for symbol in ["AUDUSD", "NZDUSD", "USDCAD"]:
            base = Decimal(BASE_PRICES.get(symbol, "1.0"))
            price = base + Decimal(str(i * 0.0001))
            await simulate_candle(symbol, price)
        await asyncio.sleep(0.5)
    
    print("\n" + "=" * 60)
    print("✅ ТЕСТ ЗАВЕРШЁН")
    print("=" * 60)
    print("\nПроверь WebSocket клиент — должны были прийти:")
    print("  - 3 свечи (EURUSD, GBPUSD, USDJPY)")
    print("  - 3 созданных уровня (EURUSD resistance, GBPUSD support, USDJPY resistance)")
    print("  - 2 пробитых уровня (EURUSD resistance, USDJPY support)")
    print("  - 9 свечей быстрой серии (AUDUSD, NZDUSD, USDCAD x3)")


if __name__ == "__main__":
    asyncio.run(main())
