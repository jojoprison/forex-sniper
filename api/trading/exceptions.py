from __future__ import annotations

from rest_framework import status
from rest_framework.exceptions import APIException


class TradingAPIError(APIException):
    """Base exception for Trading API."""

    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    default_detail = "A trading API error occurred."
    default_code = "trading_error"


class SymbolNotFoundError(TradingAPIError):
    """Symbol not found."""

    status_code = status.HTTP_404_NOT_FOUND
    default_detail = "Symbol not found."
    default_code = "symbol_not_found"


class CTraderConnectionError(TradingAPIError):
    """cTrader API connection error."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = "Unable to connect to cTrader API."
    default_code = "ctrader_connection_error"


class InsufficientDataError(TradingAPIError):
    """Not enough data for calculation."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Insufficient data for the requested calculation."
    default_code = "insufficient_data"


class InvalidTimeRangeError(TradingAPIError):
    """Invalid time range."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Invalid time range specified."
    default_code = "invalid_time_range"
