"""
Tests for the error handling module.
"""

import os
import sys
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from errors import (
    PortfolioToolsError, ExchangeConnectionError, ExchangeNotSupportedError,
    InvalidCredentialsError, SymbolNotFoundError, InsufficientDataError,
    ScannerAlreadyRunningError, ScannerNotRunningError, StrategyNotFoundError,
    TradeExecutionError, InvalidParameterError,
)


class TestPortfolioToolsError:

    def test_base_error(self):
        err = PortfolioToolsError("test error", "TEST_CODE", 418)
        assert err.message == "test error"
        assert err.code == "TEST_CODE"
        assert err.status_code == 418
        assert str(err) == "test error"

    def test_default_values(self):
        err = PortfolioToolsError("oops")
        assert err.code == "INTERNAL_ERROR"
        assert err.status_code == 500


class TestExchangeConnectionError:

    def test_timeout_message(self):
        err = ExchangeConnectionError("binance", "Connection timeout after 30s")
        assert "not responding" in err.message
        assert err.status_code == 502

    def test_forbidden_message(self):
        err = ExchangeConnectionError("binance", "403 Forbidden")
        assert "permissions" in err.message

    def test_unauthorized_message(self):
        err = ExchangeConnectionError("binance", "401 Unauthorized")
        assert "credentials are invalid" in err.message

    def test_rate_limit_message(self):
        err = ExchangeConnectionError("mexc", "429 Too Many Requests")
        assert "Too many requests" in err.message

    def test_generic_detail(self):
        err = ExchangeConnectionError("bybit", "Some weird error")
        assert "Some weird error" in err.message

    def test_no_detail(self):
        err = ExchangeConnectionError("binance")
        assert "internet connection" in err.message


class TestExchangeNotSupportedError:

    def test_message_includes_exchange(self):
        err = ExchangeNotSupportedError("kraken")
        assert "kraken" in err.message
        assert err.status_code == 400

    def test_lists_supported(self):
        err = ExchangeNotSupportedError("kraken")
        assert "Binance" in err.message


class TestInvalidCredentialsError:

    def test_message(self):
        err = InvalidCredentialsError("mexc")
        assert "mexc" in err.message
        assert "Settings" in err.message
        assert err.status_code == 400


class TestSymbolNotFoundError:

    def test_with_exchange(self):
        err = SymbolNotFoundError("XYZUSDT", "binance")
        assert "XYZUSDT" in err.message
        assert "binance" in err.message
        assert err.status_code == 404

    def test_without_exchange(self):
        err = SymbolNotFoundError("XYZUSDT")
        assert "XYZUSDT" in err.message


class TestInsufficientDataError:

    def test_message(self):
        err = InsufficientDataError("BTCUSDT", 10, 50)
        assert "10" in err.message
        assert "50" in err.message
        assert err.status_code == 422


class TestScannerErrors:

    def test_already_running(self):
        err = ScannerAlreadyRunningError()
        assert "already running" in err.message
        assert err.status_code == 409

    def test_not_running(self):
        err = ScannerNotRunningError()
        assert "not currently running" in err.message
        assert err.status_code == 409


class TestStrategyNotFoundError:

    def test_message(self):
        err = StrategyNotFoundError("magic_indicator", ["rsi", "macd"])
        assert "magic_indicator" in err.message
        assert "rsi" in err.message
        assert "macd" in err.message
        assert err.status_code == 400


class TestTradeExecutionError:

    def test_balance_message(self):
        err = TradeExecutionError("BTCUSDT", "insufficient balance")
        assert "balance" in err.message

    def test_min_notional_message(self):
        err = TradeExecutionError("BTCUSDT", "MIN_NOTIONAL filter failed")
        assert "minimum required" in err.message

    def test_generic_message(self):
        err = TradeExecutionError("BTCUSDT")
        assert "BTCUSDT" in err.message
        assert err.status_code == 400


class TestInvalidParameterError:

    def test_message(self):
        err = InvalidParameterError("Period must be positive")
        assert err.message == "Period must be positive"
        assert err.status_code == 400
