#!/usr/bin/env python
"""Простой WebSocket клиент для просмотра событий.

Запуск:
    source .venv/bin/activate
    python scripts/ws_client.py
"""

from __future__ import annotations

import asyncio
import json
import sys

try:
    import websockets
except ImportError:
    print("❌ Установи websockets: pip install websockets")
    sys.exit(1)


async def listen_websocket(url: str = "ws://localhost:8017/ws/trading/") -> None:
    """Слушать WebSocket и выводить события."""
    print(f"🔌 Подключаюсь к {url}...")
    
    try:
        async with websockets.connect(url) as ws:
            print("✅ Подключено! Жду события...\n")
            print("=" * 60)
            
            async for message in ws:
                data = json.loads(message)
                msg_type = data.get("type", "unknown")
                
                if msg_type == "snapshot":
                    # Snapshot — показываем краткую сводку
                    print(f"📦 SNAPSHOT получен:")
                    if "data" in data:
                        # Multi-symbol format
                        for symbol, info in data["data"].items():
                            candles_count = len(info.get("candles", []))
                            levels_count = len(info.get("levels", []))
                            print(f"   {symbol}: {candles_count} свечей, {levels_count} уровней")
                    else:
                        # Single symbol format
                        symbol = data.get("symbol", "?")
                        candles_count = len(data.get("candles", []))
                        levels_count = len(data.get("levels", []))
                        print(f"   {symbol}: {candles_count} свечей, {levels_count} уровней")
                    print("-" * 60)
                
                elif msg_type == "candle":
                    # Свеча (flat format)
                    symbol = data.get("symbol", "?")
                    close = data.get("close", "?")
                    ts = data.get("timestamp", "?")
                    print(f"📊 CANDLE [{symbol}] close={close} time={ts[:19] if ts and len(ts) > 19 else ts}")
                
                elif msg_type == "level":
                    # Уровень (flat format)
                    symbol = data.get("symbol", "?")
                    action = data.get("action", "?")
                    level_type = data.get("level_type", "?")
                    price = data.get("price", "?")
                    
                    emoji = "📈" if action == "created" else "💥" if action == "broken" else "🔴"
                    print(f"{emoji} LEVEL [{symbol}] {action.upper()} {level_type} @ {price}")
                
                elif msg_type == "pong":
                    print("🏓 PONG")
                
                else:
                    print(f"❓ {msg_type}: {json.dumps(data, indent=2)[:200]}")
                    
    except websockets.exceptions.ConnectionClosed as e:
        print(f"\n❌ Соединение закрыто: {e}")
    except ConnectionRefusedError:
        print(f"\n❌ Не удалось подключиться к {url}")
        print("   Убедись что сервер запущен (make dupb)")


if __name__ == "__main__":
    url = sys.argv[1] if len(sys.argv) > 1 else "ws://localhost:8017/ws/trading/"
    print("🎯 WebSocket Event Listener")
    print("   Ctrl+C для выхода\n")
    
    try:
        asyncio.run(listen_websocket(url))
    except KeyboardInterrupt:
        print("\n\n👋 Выход")
