"""
Tests for the Database module: CRUD operations for trades, positions, signals, and settings.
"""

import os
import sys
import json
import pytest
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from database import Database, Trade, Position, Signal, ExchangeSettings, UpcomingListing


class TestTradeOperations:

    def test_add_and_get_trade(self, tmp_db, sample_trade):
        trade_id = tmp_db.add_trade(sample_trade)
        assert trade_id > 0

        trades = tmp_db.get_trades()
        assert len(trades) == 1
        assert trades[0].symbol == "BTCUSDT"
        assert trades[0].exchange == "binance"
        assert trades[0].side == "BUY"

    def test_get_trades_by_symbol(self, tmp_db, sample_trade):
        tmp_db.add_trade(sample_trade)

        eth_trade = Trade(
            id=None, symbol="ETHUSDT", exchange="binance",
            side="BUY", quantity=0.1, price=3000.0,
            quote_amount=300.0, order_id="eth-order",
            timeframe="1d", signal_type="ENTRY",
            timestamp=datetime.now()
        )
        tmp_db.add_trade(eth_trade)

        btc_trades = tmp_db.get_trades(symbol="BTCUSDT")
        assert len(btc_trades) == 1
        assert btc_trades[0].symbol == "BTCUSDT"

    def test_trade_to_dict(self, sample_trade):
        d = sample_trade.to_dict()
        assert d["symbol"] == "BTCUSDT"
        assert isinstance(d["timestamp"], str)

    def test_get_trades_limit(self, tmp_db):
        for i in range(10):
            trade = Trade(
                id=None, symbol=f"COIN{i}USDT", exchange="binance",
                side="BUY", quantity=1.0, price=100.0,
                quote_amount=100.0, order_id=f"order-{i}",
                timeframe="1d", signal_type="ENTRY",
                timestamp=datetime.now()
            )
            tmp_db.add_trade(trade)

        trades = tmp_db.get_trades(limit=5)
        assert len(trades) == 5


class TestPositionOperations:

    def test_add_and_get_position(self, tmp_db, sample_position):
        pos_id = tmp_db.add_position(sample_position)
        assert pos_id > 0

        positions = tmp_db.get_open_positions()
        assert len(positions) == 1
        assert positions[0].symbol == "BTCUSDT"
        assert positions[0].status == "OPEN"

    def test_close_position(self, tmp_db, sample_position):
        pos_id = tmp_db.add_position(sample_position)

        tmp_db.close_position(pos_id, 55000.0, datetime.now(), 5.0, 10.0)

        open_positions = tmp_db.get_open_positions()
        assert len(open_positions) == 0

        all_positions = tmp_db.get_all_positions()
        assert len(all_positions) == 1
        assert all_positions[0].status == "CLOSED"
        assert all_positions[0].realized_pnl == 5.0

    def test_update_position_price(self, tmp_db, sample_position):
        pos_id = tmp_db.add_position(sample_position)

        tmp_db.update_position_price(pos_id, 52000.0, 2.0, 4.0)

        positions = tmp_db.get_open_positions()
        assert positions[0].current_price == 52000.0
        assert positions[0].unrealized_pnl == 2.0

    def test_get_position_by_symbol(self, tmp_db, sample_position):
        tmp_db.add_position(sample_position)

        pos = tmp_db.get_position_by_symbol("BTCUSDT", "binance", "1d")
        assert pos is not None
        assert pos.symbol == "BTCUSDT"

        no_pos = tmp_db.get_position_by_symbol("ETHUSDT", "binance", "1d")
        assert no_pos is None

    def test_position_update_unrealized(self):
        pos = Position(
            id=1, symbol="BTCUSDT", exchange="binance",
            timeframe="1d", quantity=0.1, entry_price=50000.0,
            entry_time=datetime.now()
        )
        pos.update_unrealized(55000.0)
        assert pos.current_price == 55000.0
        assert pos.unrealized_pnl == 500.0  # (55000 - 50000) * 0.1
        assert abs(pos.unrealized_pnl_pct - 10.0) < 0.01

    def test_position_to_dict(self, sample_position):
        d = sample_position.to_dict()
        assert d["symbol"] == "BTCUSDT"
        assert isinstance(d["entry_time"], str)
        assert d["exit_time"] is None


class TestSignalOperations:

    def test_add_and_get_signal(self, tmp_db, sample_signal):
        signal_id = tmp_db.add_signal(sample_signal)
        assert signal_id > 0

        signals = tmp_db.get_signals()
        assert len(signals) == 1
        assert signals[0].symbol == "ETHUSDT"
        assert signals[0].strategy_name == "gaussian_channel"

    def test_get_virgin_signals(self, tmp_db, sample_signal):
        tmp_db.add_signal(sample_signal)

        # Add a non-virgin signal
        all_signal = Signal(
            id=None, symbol="BTCUSDT", exchange="binance",
            timeframe="1d", signal_type="LONG_ENTRY",
            price=50000.0, hband=51000.0, lband=49000.0,
            filter_value=50000.0, is_first_trigger=False,
            timestamp=datetime.now(), signal_category="ALL",
            strategy_name="rsi", indicator_data='{"rsi": 35.0}'
        )
        tmp_db.add_signal(all_signal)

        virgin_signals = tmp_db.get_signals(category="VIRGIN")
        assert len(virgin_signals) == 1
        assert virgin_signals[0].symbol == "ETHUSDT"

    def test_mark_signal_executed(self, tmp_db, sample_signal):
        signal_id = tmp_db.add_signal(sample_signal)
        tmp_db.mark_signal_executed(signal_id)

        signals = tmp_db.get_signals()
        assert signals[0].executed is True

    def test_has_signal_for_candle(self, tmp_db, sample_signal):
        tmp_db.add_signal(sample_signal)

        has = tmp_db.has_signal_for_candle("ETHUSDT", "1d", datetime.now() - timedelta(hours=1))
        assert has is True

        has = tmp_db.has_signal_for_candle("ETHUSDT", "1d", datetime.now() + timedelta(hours=1))
        assert has is False

    def test_signal_to_dict_parses_indicator_data(self, sample_signal):
        d = sample_signal.to_dict()
        assert "indicator_values" in d
        assert d["indicator_values"]["filter"] == 3000.0

    def test_signal_to_dict_handles_empty_indicator_data(self):
        signal = Signal(
            id=1, symbol="BTCUSDT", exchange="binance",
            timeframe="1d", signal_type="LONG_ENTRY",
            price=50000.0, hband=0, lband=0, filter_value=0,
            is_first_trigger=False, timestamp=datetime.now(),
            indicator_data=""
        )
        d = signal.to_dict()
        assert d["indicator_values"] == {}

    def test_signal_strategy_name_stored(self, tmp_db):
        signal = Signal(
            id=None, symbol="BTCUSDT", exchange="binance",
            timeframe="1d", signal_type="LONG_ENTRY",
            price=50000.0, hband=0, lband=0, filter_value=0,
            is_first_trigger=False, timestamp=datetime.now(),
            strategy_name="macd",
            indicator_data='{"macd": 100}'
        )
        tmp_db.add_signal(signal)

        signals = tmp_db.get_signals()
        assert signals[0].strategy_name == "macd"


class TestExchangeSettings:

    def test_save_and_get_settings(self, tmp_db, sample_exchange_settings):
        tmp_db.save_exchange_settings(sample_exchange_settings)

        settings = tmp_db.get_exchange_settings("binance")
        assert settings is not None
        assert settings.exchange == "binance"
        # Decrypted values should match original
        assert settings.api_key == "test_api_key_12345"
        assert settings.api_secret == "test_api_secret_67890"
        assert settings.testnet is True

    def test_get_all_exchange_settings(self, tmp_db, sample_exchange_settings):
        tmp_db.save_exchange_settings(sample_exchange_settings)

        mexc_settings = ExchangeSettings(
            id=None, exchange="mexc",
            api_key="mexc_key", api_secret="mexc_secret",
            testnet=False, enabled=True,
            position_size_usdt=200.0, auto_trade=True
        )
        tmp_db.save_exchange_settings(mexc_settings)

        all_settings = tmp_db.get_all_exchange_settings()
        assert len(all_settings) == 2

    def test_settings_update_replaces(self, tmp_db, sample_exchange_settings):
        tmp_db.save_exchange_settings(sample_exchange_settings)

        updated = ExchangeSettings(
            id=None, exchange="binance",
            api_key="new_key_abc", api_secret="new_secret_xyz",
            testnet=False, enabled=True,
            position_size_usdt=500.0, auto_trade=True
        )
        tmp_db.save_exchange_settings(updated)

        settings = tmp_db.get_exchange_settings("binance")
        assert settings.api_key == "new_key_abc"
        assert settings.enabled is True

    def test_settings_to_dict_masks_keys(self, sample_exchange_settings):
        d = sample_exchange_settings.to_dict()
        assert d["api_key"].startswith("***")
        assert d["api_secret"].startswith("***")
        # Last 4 chars should be visible
        assert d["api_key"].endswith("2345")
        assert d["api_secret"].endswith("7890")

    def test_nonexistent_exchange(self, tmp_db):
        settings = tmp_db.get_exchange_settings("nonexistent")
        assert settings is None


class TestPnLCalculations:

    def test_total_pnl_empty(self, tmp_db):
        pnl = tmp_db.get_total_pnl()
        assert pnl["realized_pnl"] == 0
        assert pnl["unrealized_pnl"] == 0
        assert pnl["total_pnl"] == 0

    def test_total_pnl_with_positions(self, tmp_db):
        pos1 = Position(
            id=None, symbol="BTCUSDT", exchange="binance",
            timeframe="1d", quantity=0.1, entry_price=50000.0,
            entry_time=datetime.now()
        )
        pos1_id = tmp_db.add_position(pos1)
        tmp_db.update_position_price(pos1_id, 55000.0, 500.0, 10.0)

        pos2 = Position(
            id=None, symbol="ETHUSDT", exchange="binance",
            timeframe="1d", quantity=1.0, entry_price=3000.0,
            entry_time=datetime.now()
        )
        pos2_id = tmp_db.add_position(pos2)
        tmp_db.close_position(pos2_id, 3300.0, datetime.now(), 300.0, 10.0)

        pnl = tmp_db.get_total_pnl()
        assert pnl["realized_pnl"] == 300.0
        assert pnl["unrealized_pnl"] == 500.0
        assert pnl["total_pnl"] == 800.0


class TestUpcomingListings:

    def test_add_and_get_listing(self, tmp_db):
        listing = UpcomingListing(
            id=None, symbol="NEWCOIN", base_asset="NEWCOIN",
            exchange="binance",
            listing_date=datetime.utcnow() + timedelta(days=1),
            announcement_url="https://example.com",
            trading_pairs="NEWCOIN/USDT",
            source="manual", notes="Test", notified=False,
            created_at=datetime.utcnow()
        )
        listing_id = tmp_db.add_upcoming_listing(listing)
        assert listing_id > 0

        listings = tmp_db.get_upcoming_listings()
        assert len(listings) >= 1

    def test_delete_listing(self, tmp_db):
        listing = UpcomingListing(
            id=None, symbol="DELCOIN", base_asset="DELCOIN",
            exchange="binance",
            listing_date=datetime.utcnow() + timedelta(days=2),
            announcement_url=None,
            trading_pairs="", source="manual", notes="",
            notified=False, created_at=datetime.utcnow()
        )
        listing_id = tmp_db.add_upcoming_listing(listing)
        tmp_db.delete_upcoming_listing(listing_id)

        listings = tmp_db.get_upcoming_listings()
        assert not any(l.symbol == "DELCOIN" for l in listings)

    def test_listing_to_dict_has_countdown(self):
        listing = UpcomingListing(
            id=1, symbol="FUTCOIN", base_asset="FUTCOIN",
            exchange="binance",
            listing_date=datetime.utcnow() + timedelta(hours=5),
            announcement_url=None, trading_pairs="",
            source="manual", notes="", notified=False,
            created_at=datetime.utcnow()
        )
        d = listing.to_dict()
        assert d["countdown_hours"] > 0
        assert "h" in d["countdown_text"]


class TestAppSettings:

    def test_set_and_get_setting(self, tmp_db):
        tmp_db.set_setting("theme", "dark")
        assert tmp_db.get_setting("theme") == "dark"

    def test_get_setting_default(self, tmp_db):
        assert tmp_db.get_setting("nonexistent", "default") == "default"

    def test_set_complex_setting(self, tmp_db):
        data = {"key": "value", "list": [1, 2, 3]}
        tmp_db.set_setting("complex", data)
        assert tmp_db.get_setting("complex") == data
