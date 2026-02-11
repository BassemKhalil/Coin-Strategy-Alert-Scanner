"""
MACD (Moving Average Convergence Divergence) Strategy
Buy on MACD line crossing above signal line, sell on crossing below.
"""

import numpy as np
import pandas as pd
from typing import Dict, List

from strategies.base import BaseStrategy, StrategyParameter, SignalType


class MACDStrategy(BaseStrategy):

    @property
    def name(self) -> str:
        return "macd"

    @property
    def display_name(self) -> str:
        return "MACD Crossover"

    @property
    def description(self) -> str:
        return (
            "Generates buy signals when the MACD line crosses above the signal line "
            "and sell signals when it crosses below. Uses EMA-based calculation."
        )

    @property
    def parameters(self) -> List[StrategyParameter]:
        return [
            StrategyParameter("fast_period", "Fast EMA", "int", 12, 2, 100, 1,
                              "Fast EMA period"),
            StrategyParameter("slow_period", "Slow EMA", "int", 26, 5, 200, 1,
                              "Slow EMA period"),
            StrategyParameter("signal_period", "Signal EMA", "int", 9, 2, 50, 1,
                              "Signal line EMA period"),
        ]

    def _validate_params(self):
        super()._validate_params()
        fast = self.get_param('fast_period')
        slow = self.get_param('slow_period')
        if fast >= slow:
            raise ValueError("Fast period must be less than slow period")

    def calculate(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        df.columns = df.columns.str.lower()

        fast = self.get_param('fast_period')
        slow = self.get_param('slow_period')
        signal_period = self.get_param('signal_period')

        df['ema_fast'] = df['close'].ewm(span=fast, adjust=False).mean()
        df['ema_slow'] = df['close'].ewm(span=slow, adjust=False).mean()
        df['macd'] = df['ema_fast'] - df['ema_slow']
        df['macd_signal'] = df['macd'].ewm(span=signal_period, adjust=False).mean()
        df['macd_histogram'] = df['macd'] - df['macd_signal']

        df['prev_macd'] = df['macd'].shift(1)
        df['prev_signal'] = df['macd_signal'].shift(1)

        # Buy: MACD crosses above signal line
        df['long_entry'] = (df['prev_macd'] <= df['prev_signal']) & (df['macd'] > df['macd_signal'])
        # Sell: MACD crosses below signal line
        df['close_long'] = (df['prev_macd'] >= df['prev_signal']) & (df['macd'] < df['macd_signal'])

        df['signal'] = SignalType.NONE.value
        df.loc[df['long_entry'], 'signal'] = SignalType.LONG_ENTRY.value
        df.loc[df['close_long'], 'signal'] = SignalType.LONG_EXIT.value

        df.drop(['ema_fast', 'ema_slow', 'prev_macd', 'prev_signal', 'long_entry', 'close_long'],
                axis=1, inplace=True, errors='ignore')
        return df

    def _extract_indicators(self, last_row) -> Dict[str, float]:
        return {
            'macd': float(last_row.get('macd', 0)),
            'macd_signal': float(last_row.get('macd_signal', 0)),
            'macd_histogram': float(last_row.get('macd_histogram', 0)),
        }

    def _get_position_status(self, last_row) -> str:
        macd = last_row.get('macd', 0)
        signal = last_row.get('macd_signal', 0)
        if macd > signal:
            return 'bullish'
        elif macd < signal:
            return 'bearish'
        return 'neutral'
