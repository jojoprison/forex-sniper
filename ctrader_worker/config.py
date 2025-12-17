"""Конфигурация cTrader Worker."""

from __future__ import annotations

import os

from dotenv import load_dotenv

load_dotenv()

# cTrader API credentials
CTRADER_CLIENT_ID = os.getenv("CTRADER_CLIENT_ID", "")
CTRADER_CLIENT_SECRET = os.getenv("CTRADER_CLIENT_SECRET", "")
CTRADER_ACCESS_TOKEN = os.getenv("CTRADER_ACCESS_TOKEN", "")
CTRADER_ACCOUNT_ID = os.getenv("CTRADER_ACCOUNT_ID", "")
CTRADER_HOST_TYPE = os.getenv("CTRADER_HOST_TYPE", "demo")  # demo or live

# Redis для публикации событий
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")

# Символы для отслеживания
SYMBOLS = os.getenv("CTRADER_SYMBOLS", "EURUSD,USDJPY").split(",")

# Таймфрейм (M1 = 1 минута)
TIMEFRAME = os.getenv("CTRADER_TIMEFRAME", "M1")

# Количество исторических свечей для загрузки
HISTORICAL_CANDLES_LIMIT = int(os.getenv("CTRADER_HISTORICAL_LIMIT", "50000"))

# Redis channels
CANDLE_CHANNEL = "ctrader:candles"
SYMBOL_CHANNEL = "ctrader:symbols"
STATUS_CHANNEL = "ctrader:status"
