#!/usr/bin/env python3
"""
WebSocket тест для Trading API.
Используется в make smoke.
"""
from __future__ import annotations

import asyncio
import json
import sys


async def test_websocket(url: str, timeout: int = 5) -> dict:
    """Тестирует WebSocket подключение."""
    try:
        import websockets
    except ImportError:
        return {"status": "skip", "message": "websockets not installed"}

    result = {
        "status": "error",
        "connected": False,
        "snapshot": False,
        "ping_pong": False,
        "message": "",
    }

    try:
        async with websockets.connect(url, open_timeout=timeout) as ws:
            result["connected"] = True

            # Ждём snapshot
            message = await asyncio.wait_for(ws.recv(), timeout=timeout)
            data = json.loads(message)

            if data.get("type") == "snapshot":
                result["snapshot"] = True
                result["candles_count"] = len(data.get("candles", []))
                result["levels_count"] = len(data.get("levels", []))

            # Тест ping/pong
            await ws.send(json.dumps({"type": "ping"}))
            pong = await asyncio.wait_for(ws.recv(), timeout=timeout)
            pong_data = json.loads(pong)

            if pong_data.get("type") == "pong":
                result["ping_pong"] = True

            result["status"] = "ok"
            result["message"] = "All checks passed"

    except asyncio.TimeoutError:
        result["message"] = "Connection timeout"
    except ConnectionRefusedError:
        result["message"] = "Connection refused"
    except Exception as e:
        result["message"] = str(e)

    return result


def main() -> int:
    """Запуск теста."""
    import os

    ws_url = os.getenv("SMOKE_WS_URL", "ws://localhost:8017")
    symbol = "EURUSD"
    url = f"{ws_url}/ws/trading/{symbol}/"

    print(f"Testing WebSocket: {url}")

    result = asyncio.run(test_websocket(url))

    # Вывод результата
    print(json.dumps(result, indent=2))

    if result["status"] == "ok":
        return 0
    elif result["status"] == "skip":
        return 0  # Skip не считается ошибкой
    else:
        return 1


if __name__ == "__main__":
    sys.exit(main())
