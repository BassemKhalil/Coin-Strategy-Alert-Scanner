"""
Base Strategy Module
Abstract base class and common types for all trading strategies.
"""

import pandas as pd
import numpy as np
from abc import ABC, abstractmethod
from dataclasses import dataclass, asdict, field
from typing import Any, List, Dict, Optional
from enum import Enum


class SignalType(Enum):
    NONE = 0
    LONG_ENTRY = 1
    LONG_EXIT = -1


@dataclass
class StrategyParameter:
    """Defines a configurable parameter for a strategy."""
    name: str
    display_name: str
    param_type: str  # 'int', 'float', 'bool'
    default: Any
    min_value: Any = None
    max_value: Any = None
    step: Any = None
    description: str = ""

    def to_dict(self):
        return asdict(self)


@dataclass
class SignalResult:
    """Result from a strategy signal calculation."""
    symbol: str
    timeframe: str
    strategy: str
    signal: SignalType
    close: float
    indicator_values: Dict[str, float] = field(default_factory=dict)
    position_status: str = "neutral"
    timestamp: str = ""
    is_first_trigger: bool = False
    total_historical_triggers: int = 0
    # Backward-compat fields for Gaussian Channel
    filter_value: float = 0.0
    hband: float = 0.0
    lband: float = 0.0

    def to_dict(self) -> dict:
        d = asdict(self)
        d['signal'] = self.signal.value
        d['signal_name'] = self.signal.name
        return d


class BaseStrategy(ABC):
    """Abstract base class for all trading strategies."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique identifier for the strategy (e.g. 'gaussian_channel')."""
        pass

    @property
    @abstractmethod
    def display_name(self) -> str:
        """Human-readable name (e.g. 'Gaussian Channel v3.1')."""
        pass

    @property
    @abstractmethod
    def description(self) -> str:
        """Short description of the strategy."""
        pass

    @property
    @abstractmethod
    def parameters(self) -> List[StrategyParameter]:
        """List of configurable parameters."""
        pass

    def __init__(self, **kwargs):
        self._params = {}
        for param in self.parameters:
            value = kwargs.get(param.name, param.default)
            # Type coerce
            if param.param_type == 'int' and value is not None:
                value = int(value)
            elif param.param_type == 'float' and value is not None:
                value = float(value)
            elif param.param_type == 'bool' and value is not None:
                value = bool(value)
            self._params[param.name] = value
        self._validate_params()

    def _validate_params(self):
        """Override to add custom parameter validation."""
        for param in self.parameters:
            value = self._params.get(param.name)
            if value is None:
                continue
            if param.min_value is not None and value < param.min_value:
                raise ValueError(
                    f"Parameter '{param.display_name}' must be at least {param.min_value}, got {value}"
                )
            if param.max_value is not None and value > param.max_value:
                raise ValueError(
                    f"Parameter '{param.display_name}' must be at most {param.max_value}, got {value}"
                )

    def get_param(self, name: str) -> Any:
        return self._params.get(name)

    def get_params_dict(self) -> dict:
        return dict(self._params)

    @abstractmethod
    def calculate(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Apply strategy to OHLCV data.

        Must add a 'signal' column with SignalType values:
          1 = LONG_ENTRY, -1 = LONG_EXIT, 0 = NONE

        Args:
            df: DataFrame with columns: open, high, low, close, volume
        Returns:
            DataFrame with added indicator columns and 'signal' column.
        """
        pass

    @abstractmethod
    def _extract_indicators(self, last_row) -> Dict[str, float]:
        """Extract strategy-specific indicator values from the last row."""
        pass

    @abstractmethod
    def _get_position_status(self, last_row) -> str:
        """Determine position status from the last row."""
        pass

    def get_signal(self, df: pd.DataFrame, symbol: str, timeframe: str,
                   on_every_tick: bool = False) -> SignalResult:
        """
        Get current signal for a symbol.

        When on_every_tick=False (default / "On Close"):
            Uses the second-to-last row (last completed candle) for signal
            detection to avoid false triggers from still-forming candles.

        When on_every_tick=True:
            Uses the last row (current forming candle) for both signal
            detection and indicator display, matching TradingView's
            "On every tick" behaviour.
        """
        result = self.calculate(df)

        if len(result) < 2:
            return SignalResult(
                symbol=symbol, timeframe=timeframe, strategy=self.name,
                signal=SignalType.NONE, close=float(result.iloc[-1]['close']),
                timestamp=str(result.index[-1]),
            )

        if on_every_tick:
            # Use the current (forming) candle for signals AND indicators
            signal_row = result.iloc[-1]
            display_row = result.iloc[-1]
            trigger_data = result
        else:
            # Use the last COMPLETED (closed) candle for signals AND indicators
            signal_row = result.iloc[-2]
            display_row = result.iloc[-2]
            trigger_data = result.iloc[:-1]

        indicators = self._extract_indicators(display_row)
        position_status = self._get_position_status(display_row)

        long_entries = trigger_data[trigger_data['signal'] == SignalType.LONG_ENTRY.value]
        total_triggers = len(long_entries)
        signal_value = int(signal_row['signal'])
        is_first = (signal_value == SignalType.LONG_ENTRY.value) and total_triggers == 1

        return SignalResult(
            symbol=symbol,
            timeframe=timeframe,
            strategy=self.name,
            signal=SignalType(signal_value),
            close=float(display_row['close']),
            indicator_values=indicators,
            position_status=position_status,
            timestamp=str(trigger_data.index[-1]),
            is_first_trigger=is_first,
            total_historical_triggers=total_triggers,
            # Backward compat
            filter_value=indicators.get('filter', 0.0),
            hband=indicators.get('hband', 0.0),
            lband=indicators.get('lband', 0.0),
        )

    def info(self) -> dict:
        """Return strategy metadata for API responses."""
        return {
            'name': self.name,
            'display_name': self.display_name,
            'description': self.description,
            'parameters': [p.to_dict() for p in self.parameters],
            'current_params': self.get_params_dict(),
        }
