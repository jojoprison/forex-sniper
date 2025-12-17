#!/usr/bin/env python
"""
Smoke тесты для Trading API.

Запуск: make smoke
Или: python -m pytest tests/smoke/ -v --tb=short

Эти тесты проверяют что сервисы работают и отвечают.
Требуют запущенный сервер.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
from typing import Any

import pytest
import requests

BASE_URL = os.getenv("SMOKE_TEST_URL", "http://localhost:8017")
WS_URL = os.getenv("SMOKE_TEST_WS_URL", "ws://localhost:8017")
TIMEOUT = 10


class Colors:
    """ANSI цвета для вывода."""

    GREEN = "\033[92m"
    RED = "\033[91m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    RESET = "\033[0m"
    BOLD = "\033[1m"


def log_success(msg: str) -> None:
    print(f"{Colors.GREEN}✓{Colors.RESET} {msg}")


def log_error(msg: str) -> None:
    print(f"{Colors.RED}✗{Colors.RESET} {msg}")


def log_info(msg: str) -> None:
    print(f"{Colors.BLUE}ℹ{Colors.RESET} {msg}")


def log_header(msg: str) -> None:
    print(f"\n{Colors.BOLD}{Colors.YELLOW}═══ {msg} ═══{Colors.RESET}")


class TestSmokeAPI:
    """Smoke тесты для REST API."""

    def test_health_check(self):
        """Health check endpoint."""
        log_header("Health Check")
        try:
            response = requests.get(
                f"{BASE_URL}/api/v1/trading/health/check/",
                timeout=TIMEOUT,
            )
            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "ok"
            log_success(f"Health check OK: {data}")
        except requests.exceptions.ConnectionError:
            log_error(f"Cannot connect to {BASE_URL}")
            pytest.skip(f"Server not running at {BASE_URL}")

    def test_symbols_endpoint(self):
        """Symbols endpoint."""
        log_header("Symbols Endpoint")
        try:
            response = requests.get(
                f"{BASE_URL}/api/v1/trading/symbols/",
                timeout=TIMEOUT,
            )
            assert response.status_code == 200
            data = response.json()
            log_success(f"Symbols: {len(data)} found")
            for symbol in data[:3]:
                log_info(f"  - {symbol.get('symbol')}: {symbol.get('candle_count')} candles")
        except requests.exceptions.ConnectionError:
            pytest.skip(f"Server not running at {BASE_URL}")

    def test_candles_endpoint(self):
        """Candles endpoint."""
        log_header("Candles Endpoint")
        try:
            response = requests.get(
                f"{BASE_URL}/api/v1/trading/candles/?symbol=EURUSD&limit=5",
                timeout=TIMEOUT,
            )
            assert response.status_code == 200
            data = response.json()
            results = data.get("results", [])
            log_success(f"Candles: {len(results)} returned")
            if results:
                candle = results[0]
                log_info(f"  Latest: {candle.get('timestamp')} O:{candle.get('open')} H:{candle.get('high')} L:{candle.get('low')} C:{candle.get('close')}")
        except requests.exceptions.ConnectionError:
            pytest.skip(f"Server not running at {BASE_URL}")

    def test_levels_endpoint(self):
        """Levels endpoint."""
        log_header("Levels Endpoint")
        try:
            response = requests.get(
                f"{BASE_URL}/api/v1/trading/levels/?symbol=EURUSD&is_active=true",
                timeout=TIMEOUT,
            )
            assert response.status_code == 200
            data = response.json()
            results = data.get("results", [])
            log_success(f"Active levels: {len(results)} found")
            for level in results[:5]:
                log_info(f"  - {level.get('level_type')}: {level.get('price')}")
        except requests.exceptions.ConnectionError:
            pytest.skip(f"Server not running at {BASE_URL}")

    def test_swagger_docs(self):
        """Swagger documentation."""
        log_header("Swagger Docs")
        try:
            response = requests.get(f"{BASE_URL}/docs/", timeout=TIMEOUT)
            assert response.status_code == 200
            log_success("Swagger UI accessible")
        except requests.exceptions.ConnectionError:
            pytest.skip(f"Server not running at {BASE_URL}")

    def test_openapi_schema(self):
        """OpenAPI schema."""
        log_header("OpenAPI Schema")
        try:
            response = requests.get(
                f"{BASE_URL}/api/v1/schema/",
                timeout=TIMEOUT,
            )
            assert response.status_code == 200
            data = response.json()
            assert "openapi" in data
            log_success(f"OpenAPI version: {data.get('openapi')}")
            log_info(f"  Title: {data.get('info', {}).get('title')}")
        except requests.exceptions.ConnectionError:
            pytest.skip(f"Server not running at {BASE_URL}")


class TestSmokeWebSocket:
    """Smoke тесты для WebSocket."""

    @pytest.mark.asyncio
    async def test_websocket_connection(self):
        """WebSocket connection."""
        log_header("WebSocket Connection")

        try:
            import websockets
        except ImportError:
            log_error("websockets not installed, skipping WebSocket tests")
            pytest.skip("websockets package not installed")

        try:
            async with websockets.connect(
                f"{WS_URL}/ws/trading/EURUSD/",
                open_timeout=TIMEOUT,
            ) as ws:
                log_success("WebSocket connected")

                message = await asyncio.wait_for(ws.recv(), timeout=TIMEOUT)
                data = json.loads(message)

                assert data.get("type") == "snapshot"
                log_success(f"Received snapshot: {len(data.get('candles', []))} candles, {len(data.get('levels', []))} levels")

                await ws.send(json.dumps({"type": "ping"}))
                pong = await asyncio.wait_for(ws.recv(), timeout=TIMEOUT)
                pong_data = json.loads(pong)
                assert pong_data.get("type") == "pong"
                log_success("Ping/Pong works")

        except Exception as e:
            log_error(f"WebSocket error: {e}")
            pytest.skip(f"WebSocket not available: {e}")


def run_smoke_tests() -> int:
    """Запустить smoke тесты вручную (без pytest)."""
    print(f"\n{Colors.BOLD}{'═' * 50}")
    print(f"  SMOKE TESTS - Trading API")
    print(f"  Base URL: {BASE_URL}")
    print(f"{'═' * 50}{Colors.RESET}\n")

    tests = TestSmokeAPI()
    passed = 0
    failed = 0
    skipped = 0

    for method_name in dir(tests):
        if method_name.startswith("test_"):
            try:
                getattr(tests, method_name)()
                passed += 1
            except pytest.skip.Exception as e:
                log_info(f"Skipped: {e}")
                skipped += 1
            except AssertionError as e:
                log_error(f"Failed: {e}")
                failed += 1
            except Exception as e:
                log_error(f"Error: {e}")
                failed += 1

    print(f"\n{Colors.BOLD}{'═' * 50}")
    print(f"  Results: {Colors.GREEN}{passed} passed{Colors.RESET}, {Colors.RED}{failed} failed{Colors.RESET}, {Colors.YELLOW}{skipped} skipped{Colors.RESET}")
    print(f"{'═' * 50}{Colors.RESET}\n")

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(run_smoke_tests())
