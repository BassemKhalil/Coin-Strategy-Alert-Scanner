"""
Shared test fixtures for Portfolio Tools backend tests.
"""

import os
import sys
import tempfile
import pytest
import numpy as np
import pandas as pd
from datetime import datetime, timedelta

# Add backend directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from database import Database, Signal, Trade, Position, ExchangeSettings, UpcomingListing


@pytest.fixture
def tmp_db(tmp_path):
    """Create a temporary database for testing."""
    db_path = str(tmp_path / "test.db")
    db = Database(db_path=db_path)
    return db


@pytest.fixture
def sample_trade():
    """Create a sample Trade for testing."""
    return Trade(
        id=None, symbol="BTCUSDT", exchange="binance",
        side="BUY", quantity=0.001, price=50000.0,
        quote_amount=50.0, order_id="test-order-123",
        timeframe="1d", signal_type="ENTRY",
        timestamp=datetime.now()
    )


@pytest.fixture
def sample_signal():
    """Create a sample Signal for testing."""
    return Signal(
        id=None, symbol="ETHUSDT", exchange="binance",
        timeframe="1d", signal_type="LONG_ENTRY",
        price=3000.0, hband=3100.0, lband=2900.0,
        filter_value=3000.0, is_first_trigger=True,
        timestamp=datetime.now(), executed=False,
        signal_category="VIRGIN", strategy_name="gaussian_channel",
        indicator_data='{"filter": 3000.0, "hband": 3100.0, "lband": 2900.0}'
    )


@pytest.fixture
def sample_position():
    """Create a sample Position for testing."""
    return Position(
        id=None, symbol="BTCUSDT", exchange="binance",
        timeframe="1d", quantity=0.001, entry_price=50000.0,
        entry_time=datetime.now()
    )


@pytest.fixture
def sample_exchange_settings():
    """Create sample exchange settings for testing."""
    return ExchangeSettings(
        id=None, exchange="binance",
        api_key="test_api_key_12345",
        api_secret="test_api_secret_67890",
        testnet=True, enabled=False,
        position_size_usdt=100.0, auto_trade=False
    )


@pytest.fixture
def sample_ohlcv_df():
    """Create a sample OHLCV DataFrame for strategy testing."""
    np.random.seed(42)
    n = 200
    dates = pd.date_range(start='2024-01-01', periods=n, freq='D')

    # Generate a price series with trends (useful for signal generation)
    base_price = 100.0
    prices = [base_price]
    for i in range(1, n):
        change = np.random.normal(0, 2)
        # Add a trend component
        if 50 < i < 80:
            change += 1.0  # Uptrend
        elif 100 < i < 130:
            change -= 1.0  # Downtrend
        elif 150 < i < 180:
            change += 1.5  # Strong uptrend
        prices.append(max(prices[-1] + change, 10.0))

    prices = np.array(prices)
    df = pd.DataFrame({
        'open': prices * (1 + np.random.uniform(-0.01, 0.01, n)),
        'high': prices * (1 + np.random.uniform(0, 0.03, n)),
        'low': prices * (1 - np.random.uniform(0, 0.03, n)),
        'close': prices,
        'volume': np.random.uniform(1000, 10000, n),
    }, index=dates)

    return df
