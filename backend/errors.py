"""
Error Handling Module
Custom exceptions and error middleware for Portfolio Tools.
Provides user-friendly error messages instead of raw HTTP codes.
"""

from fastapi import Request
from fastapi.responses import JSONResponse
from typing import Optional


# === Custom Exceptions ===

class PortfolioToolsError(Exception):
    """Base exception for all Portfolio Tools errors."""

    def __init__(self, message: str, code: str = "INTERNAL_ERROR", status_code: int = 500):
        self.message = message
        self.code = code
        self.status_code = status_code
        super().__init__(self.message)


class ExchangeConnectionError(PortfolioToolsError):
    """Raised when an exchange API call fails."""

    def __init__(self, exchange: str, detail: str = ""):
        message = f"Could not connect to {exchange}. "
        if "timeout" in detail.lower():
            message += "The exchange is not responding. Please try again later."
        elif "403" in detail or "forbidden" in detail.lower():
            message += "Your API key does not have the required permissions."
        elif "401" in detail or "unauthorized" in detail.lower():
            message += "Your API credentials are invalid. Please check your API key and secret."
        elif "429" in detail or "rate" in detail.lower():
            message += "Too many requests. Please wait a moment and try again."
        elif detail:
            message += f"Details: {detail}"
        else:
            message += "Please check your internet connection and try again."
        super().__init__(message, "EXCHANGE_CONNECTION_ERROR", 502)


class ExchangeNotSupportedError(PortfolioToolsError):
    """Raised when an unsupported exchange is requested."""

    def __init__(self, exchange: str):
        supported = "Binance, MEXC, ByBit, Coinbase, HyperLiquid"
        super().__init__(
            f"'{exchange}' is not a supported exchange. Supported exchanges: {supported}",
            "EXCHANGE_NOT_SUPPORTED",
            400,
        )


class InvalidCredentialsError(PortfolioToolsError):
    """Raised when exchange credentials are missing or invalid."""

    def __init__(self, exchange: str):
        super().__init__(
            f"No API credentials configured for {exchange}. "
            f"Go to Settings and enter your {exchange} API key and secret.",
            "MISSING_CREDENTIALS",
            400,
        )


class SymbolNotFoundError(PortfolioToolsError):
    """Raised when a trading symbol cannot be found."""

    def __init__(self, symbol: str, exchange: str = ""):
        where = f" on {exchange}" if exchange else ""
        super().__init__(
            f"Symbol '{symbol}' was not found{where}. "
            "Please check the symbol name (e.g., BTCUSDT) and try again.",
            "SYMBOL_NOT_FOUND",
            404,
        )


class InsufficientDataError(PortfolioToolsError):
    """Raised when there isn't enough price data for analysis."""

    def __init__(self, symbol: str, candles: int, required: int):
        super().__init__(
            f"Not enough price history for {symbol}. "
            f"Got {candles} candles but at least {required} are needed for analysis.",
            "INSUFFICIENT_DATA",
            422,
        )


class ScannerAlreadyRunningError(PortfolioToolsError):
    """Raised when trying to start a scanner that is already running."""

    def __init__(self):
        super().__init__(
            "The scanner is already running. Stop it first before starting a new scan.",
            "SCANNER_ALREADY_RUNNING",
            409,
        )


class ScannerNotRunningError(PortfolioToolsError):
    """Raised when trying to stop a scanner that is not running."""

    def __init__(self):
        super().__init__(
            "The scanner is not currently running.",
            "SCANNER_NOT_RUNNING",
            409,
        )


class StrategyNotFoundError(PortfolioToolsError):
    """Raised when an unknown strategy name is provided."""

    def __init__(self, strategy: str, available: list):
        names = ", ".join(available)
        super().__init__(
            f"Strategy '{strategy}' not found. Available strategies: {names}",
            "STRATEGY_NOT_FOUND",
            400,
        )


class TradeExecutionError(PortfolioToolsError):
    """Raised when a trade fails to execute."""

    def __init__(self, symbol: str, detail: str = ""):
        message = f"Failed to execute trade for {symbol}. "
        if "insufficient" in detail.lower() or "balance" in detail.lower():
            message += "You do not have enough balance to execute this trade."
        elif "min" in detail.lower() or "notional" in detail.lower():
            message += "The trade amount is below the minimum required by the exchange."
        elif detail:
            message += f"Reason: {detail}"
        else:
            message += "Please check your balance and try again."
        super().__init__(message, "TRADE_EXECUTION_ERROR", 400)


class InvalidParameterError(PortfolioToolsError):
    """Raised for invalid user input."""

    def __init__(self, detail: str):
        super().__init__(detail, "INVALID_PARAMETER", 400)


# === FastAPI Exception Handlers ===

async def portfolio_tools_error_handler(request: Request, exc: PortfolioToolsError):
    """Handler for all PortfolioToolsError exceptions."""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": True,
            "code": exc.code,
            "message": exc.message,
        },
    )


async def generic_error_handler(request: Request, exc: Exception):
    """Catch-all handler for unexpected errors."""
    return JSONResponse(
        status_code=500,
        content={
            "error": True,
            "code": "INTERNAL_ERROR",
            "message": "An unexpected error occurred. Please try again or contact support.",
            "detail": str(exc) if str(exc) else None,
        },
    )


async def value_error_handler(request: Request, exc: ValueError):
    """Handler for ValueError exceptions (validation failures)."""
    return JSONResponse(
        status_code=400,
        content={
            "error": True,
            "code": "VALIDATION_ERROR",
            "message": str(exc),
        },
    )
