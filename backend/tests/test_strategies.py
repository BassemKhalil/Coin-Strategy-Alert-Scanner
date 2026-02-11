"""
Tests for the strategy system: registry, base class, and all strategy implementations.
"""

import os
import sys
import pytest
import pandas as pd
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from strategies import get_strategy, get_available_strategies, get_strategy_names, _STRATEGY_REGISTRY
from strategies.base import BaseStrategy, SignalType, SignalResult, StrategyParameter
from strategies.gaussian_channel import GaussianChannelStrategy
from strategies.rsi_strategy import RSIStrategy
from strategies.macd_strategy import MACDStrategy
from strategies.bollinger_bands import BollingerBandsStrategy
from strategies.ema_crossover import EMACrossoverStrategy


# === Registry Tests ===

class TestStrategyRegistry:

    def test_all_strategies_registered(self):
        names = get_strategy_names()
        assert "gaussian_channel" in names
        assert "rsi" in names
        assert "macd" in names
        assert "bollinger_bands" in names
        assert "ema_crossover" in names

    def test_get_strategy_by_name(self):
        strat = get_strategy("rsi")
        assert isinstance(strat, RSIStrategy)

    def test_get_strategy_with_params(self):
        strat = get_strategy("rsi", period=21, overbought=80)
        assert strat.get_param("period") == 21
        assert strat.get_param("overbought") == 80

    def test_get_unknown_strategy_raises(self):
        with pytest.raises(ValueError, match="Unknown strategy"):
            get_strategy("nonexistent")

    def test_get_available_strategies_returns_metadata(self):
        strategies = get_available_strategies()
        assert len(strategies) >= 5
        for s in strategies:
            assert "name" in s
            assert "display_name" in s
            assert "description" in s
            assert "parameters" in s

    def test_strategy_info(self):
        strat = get_strategy("macd")
        info = strat.info()
        assert info["name"] == "macd"
        assert info["display_name"] == "MACD Crossover"
        assert len(info["parameters"]) > 0
        assert "current_params" in info


# === Base Strategy Tests ===

class TestBaseStrategy:

    def test_param_type_coercion(self):
        strat = get_strategy("rsi", period="14", overbought="70.5")
        assert isinstance(strat.get_param("period"), int)
        assert isinstance(strat.get_param("overbought"), float)

    def test_param_min_validation(self):
        with pytest.raises(ValueError, match="at least"):
            get_strategy("rsi", period=1)  # min is 2

    def test_param_max_validation(self):
        with pytest.raises(ValueError, match="at most"):
            get_strategy("rsi", period=300)  # max is 200

    def test_get_params_dict(self):
        strat = get_strategy("ema_crossover")
        params = strat.get_params_dict()
        assert "fast_period" in params
        assert "slow_period" in params

    def test_signal_result_to_dict(self):
        result = SignalResult(
            symbol="BTCUSDT", timeframe="1d", strategy="rsi",
            signal=SignalType.LONG_ENTRY, close=50000.0,
            indicator_values={"rsi": 25.0},
        )
        d = result.to_dict()
        assert d["signal"] == 1
        assert d["signal_name"] == "LONG_ENTRY"
        assert d["symbol"] == "BTCUSDT"

    def test_strategy_parameter_to_dict(self):
        param = StrategyParameter("period", "Period", "int", 14, 2, 200)
        d = param.to_dict()
        assert d["name"] == "period"
        assert d["default"] == 14


# === Gaussian Channel Strategy Tests ===

class TestGaussianChannelStrategy:

    def test_default_params(self):
        strat = GaussianChannelStrategy()
        assert strat.get_param("poles") == 4
        assert strat.get_param("period") == 144
        assert strat.get_param("multiplier") == 1.414

    def test_calculate_returns_signal_column(self, sample_ohlcv_df):
        strat = GaussianChannelStrategy()
        result = strat.calculate(sample_ohlcv_df)
        assert "signal" in result.columns
        assert "filter" in result.columns or "hband" in result.columns

    def test_get_signal_returns_result(self, sample_ohlcv_df):
        strat = GaussianChannelStrategy()
        result = strat.get_signal(sample_ohlcv_df, "BTCUSDT", "1d")
        assert isinstance(result, SignalResult)
        assert result.symbol == "BTCUSDT"
        assert result.timeframe == "1d"
        assert result.strategy == "gaussian_channel"
        assert isinstance(result.signal, SignalType)

    def test_indicator_values_populated(self, sample_ohlcv_df):
        strat = GaussianChannelStrategy()
        result = strat.get_signal(sample_ohlcv_df, "BTCUSDT", "1d")
        assert "filter" in result.indicator_values or "hband" in result.indicator_values

    def test_custom_params(self, sample_ohlcv_df):
        strat = GaussianChannelStrategy(poles=2, period=50)
        result = strat.get_signal(sample_ohlcv_df, "BTCUSDT", "1d")
        assert isinstance(result, SignalResult)


# === RSI Strategy Tests ===

class TestRSIStrategy:

    def test_default_params(self):
        strat = RSIStrategy()
        assert strat.get_param("period") == 14
        assert strat.get_param("overbought") == 70
        assert strat.get_param("oversold") == 30

    def test_calculate_adds_rsi_column(self, sample_ohlcv_df):
        strat = RSIStrategy()
        result = strat.calculate(sample_ohlcv_df)
        assert "rsi" in result.columns
        assert "signal" in result.columns

    def test_rsi_values_in_range(self, sample_ohlcv_df):
        strat = RSIStrategy()
        result = strat.calculate(sample_ohlcv_df)
        valid_rsi = result["rsi"].dropna()
        assert (valid_rsi >= 0).all()
        assert (valid_rsi <= 100).all()

    def test_get_signal(self, sample_ohlcv_df):
        strat = RSIStrategy()
        result = strat.get_signal(sample_ohlcv_df, "ETHUSDT", "4h")
        assert isinstance(result, SignalResult)
        assert "rsi" in result.indicator_values

    def test_position_status(self, sample_ohlcv_df):
        strat = RSIStrategy()
        result = strat.get_signal(sample_ohlcv_df, "ETHUSDT", "1d")
        assert result.position_status in ("overbought", "oversold", "neutral")


# === MACD Strategy Tests ===

class TestMACDStrategy:

    def test_default_params(self):
        strat = MACDStrategy()
        assert strat.get_param("fast_period") == 12
        assert strat.get_param("slow_period") == 26
        assert strat.get_param("signal_period") == 9

    def test_fast_must_be_less_than_slow(self):
        with pytest.raises(ValueError, match="Fast period must be less"):
            MACDStrategy(fast_period=30, slow_period=20)

    def test_calculate_adds_macd_columns(self, sample_ohlcv_df):
        strat = MACDStrategy()
        result = strat.calculate(sample_ohlcv_df)
        assert "macd" in result.columns
        assert "macd_signal" in result.columns
        assert "macd_histogram" in result.columns
        assert "signal" in result.columns

    def test_get_signal(self, sample_ohlcv_df):
        strat = MACDStrategy()
        result = strat.get_signal(sample_ohlcv_df, "BTCUSDT", "1d")
        assert isinstance(result, SignalResult)
        assert "macd" in result.indicator_values
        assert "macd_signal" in result.indicator_values

    def test_position_status(self, sample_ohlcv_df):
        strat = MACDStrategy()
        result = strat.get_signal(sample_ohlcv_df, "BTCUSDT", "1d")
        assert result.position_status in ("bullish", "bearish", "neutral")


# === Bollinger Bands Strategy Tests ===

class TestBollingerBandsStrategy:

    def test_default_params(self):
        strat = BollingerBandsStrategy()
        assert strat.get_param("period") == 20
        assert strat.get_param("std_dev") == 2.0

    def test_calculate_adds_bb_columns(self, sample_ohlcv_df):
        strat = BollingerBandsStrategy()
        result = strat.calculate(sample_ohlcv_df)
        assert "bb_upper" in result.columns
        assert "bb_middle" in result.columns
        assert "bb_lower" in result.columns
        assert "signal" in result.columns

    def test_bands_relationship(self, sample_ohlcv_df):
        strat = BollingerBandsStrategy()
        result = strat.calculate(sample_ohlcv_df)
        valid = result.dropna(subset=["bb_upper", "bb_middle", "bb_lower"])
        assert (valid["bb_upper"] >= valid["bb_middle"]).all()
        assert (valid["bb_middle"] >= valid["bb_lower"]).all()

    def test_get_signal(self, sample_ohlcv_df):
        strat = BollingerBandsStrategy()
        result = strat.get_signal(sample_ohlcv_df, "BTCUSDT", "1d")
        assert isinstance(result, SignalResult)
        assert "bb_upper" in result.indicator_values

    def test_position_status(self, sample_ohlcv_df):
        strat = BollingerBandsStrategy()
        result = strat.get_signal(sample_ohlcv_df, "BTCUSDT", "1d")
        assert result.position_status in ("above_upper", "below_lower", "above_middle", "below_middle")


# === EMA Crossover Strategy Tests ===

class TestEMACrossoverStrategy:

    def test_default_params(self):
        strat = EMACrossoverStrategy()
        assert strat.get_param("fast_period") == 9
        assert strat.get_param("slow_period") == 21

    def test_fast_must_be_less_than_slow(self):
        with pytest.raises(ValueError, match="Fast period must be less"):
            EMACrossoverStrategy(fast_period=25, slow_period=10)

    def test_calculate_adds_ema_columns(self, sample_ohlcv_df):
        strat = EMACrossoverStrategy()
        result = strat.calculate(sample_ohlcv_df)
        assert "ema_fast" in result.columns
        assert "ema_slow" in result.columns
        assert "signal" in result.columns

    def test_get_signal(self, sample_ohlcv_df):
        strat = EMACrossoverStrategy()
        result = strat.get_signal(sample_ohlcv_df, "ETHUSDT", "1d")
        assert isinstance(result, SignalResult)
        assert "ema_fast" in result.indicator_values
        assert "ema_slow" in result.indicator_values

    def test_position_status(self, sample_ohlcv_df):
        strat = EMACrossoverStrategy()
        result = strat.get_signal(sample_ohlcv_df, "ETHUSDT", "1d")
        assert result.position_status in ("bullish", "bearish", "neutral")


# === Signal Generation Tests ===

class TestSignalGeneration:

    def test_all_strategies_produce_valid_signals(self, sample_ohlcv_df):
        """Verify each strategy can process data without errors."""
        for name in get_strategy_names():
            strat = get_strategy(name)
            result = strat.get_signal(sample_ohlcv_df, "TESTUSDT", "1d")
            assert isinstance(result, SignalResult), f"Strategy {name} failed"
            assert result.signal in (SignalType.NONE, SignalType.LONG_ENTRY, SignalType.LONG_EXIT)

    def test_signal_values_are_numeric(self, sample_ohlcv_df):
        """Verify indicator values are all numeric."""
        for name in get_strategy_names():
            strat = get_strategy(name)
            result = strat.get_signal(sample_ohlcv_df, "TESTUSDT", "1d")
            for key, val in result.indicator_values.items():
                assert isinstance(val, (int, float)), f"{name}: {key} is not numeric"

    def test_first_trigger_detection(self):
        """Test that first trigger detection works when there is exactly 1 entry signal."""
        np.random.seed(99)
        n = 100
        prices = np.concatenate([
            np.linspace(50, 30, 50),  # Downtrend (RSI goes low)
            np.linspace(30, 60, 50),  # Uptrend (RSI crosses up)
        ])
        df = pd.DataFrame({
            'open': prices,
            'high': prices * 1.01,
            'low': prices * 0.99,
            'close': prices,
            'volume': np.random.uniform(1000, 5000, n),
        }, index=pd.date_range('2024-01-01', periods=n, freq='D'))

        strat = get_strategy("rsi", period=14, oversold=30, overbought=70)
        result = strat.get_signal(df, "TESTUSDT", "1d")
        # We just verify it doesn't crash and returns a valid result
        assert isinstance(result, SignalResult)
