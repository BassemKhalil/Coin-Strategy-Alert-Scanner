"""
EMA Crossover Strategy
Buy when fast EMA crosses above slow EMA, sell when it crosses below.
"""

import numpy as np
import pandas as pd
from typing import Dict, List

from strategies.base import BaseStrategy, StrategyParameter, SignalType


class EMACrossoverStrategy(BaseStrategy):

    @property
    def name(self) -> str:
        return "ema_crossover"

    @property
    def display_name(self) -> str:
        return "EMA Crossover"

    @property
    def description(self) -> str:
        return (
            "Uses two Exponential Moving Averages. Long entry when the fast EMA "
            "crosses above the slow EMA, exit when it crosses below."
        )

    @property
    def parameters(self) -> List[StrategyParameter]:
        return [
            StrategyParameter("fast_period", "Fast EMA", "int", 9, 2, 100, 1,
                              "Fast EMA period"),
            StrategyParameter("slow_period", "Slow EMA", "int", 21, 5, 200, 1,
                              "Slow EMA period"),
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

        df['ema_fast'] = df['close'].ewm(span=fast, adjust=False).mean()
        df['ema_slow'] = df['close'].ewm(span=slow, adjust=False).mean()

        df['prev_fast'] = df['ema_fast'].shift(1)
        df['prev_slow'] = df['ema_slow'].shift(1)

        # Buy: Fast EMA crosses above slow EMA
        df['long_entry'] = (df['prev_fast'] <= df['prev_slow']) & (df['ema_fast'] > df['ema_slow'])
        # Sell: Fast EMA crosses below slow EMA
        df['close_long'] = (df['prev_fast'] >= df['prev_slow']) & (df['ema_fast'] < df['ema_slow'])

        df['signal'] = SignalType.NONE.value
        df.loc[df['long_entry'], 'signal'] = SignalType.LONG_ENTRY.value
        df.loc[df['close_long'], 'signal'] = SignalType.LONG_EXIT.value

        df.drop(['prev_fast', 'prev_slow', 'long_entry', 'close_long'],
                axis=1, inplace=True, errors='ignore')
        return df

    def _extract_indicators(self, last_row) -> Dict[str, float]:
        return {
            'ema_fast': float(last_row.get('ema_fast', 0)),
            'ema_slow': float(last_row.get('ema_slow', 0)),
        }

    def _get_position_status(self, last_row) -> str:
        fast = last_row.get('ema_fast', 0)
        slow = last_row.get('ema_slow', 0)
        if fast > slow:
            return 'bullish'
        elif fast < slow:
            return 'bearish'
        return 'neutral'
