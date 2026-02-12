"""
Bollinger Bands Strategy
Buy when price breaks above upper band, sell when it drops below.
"""

import numpy as np
import pandas as pd
from typing import Dict, List

from strategies.base import BaseStrategy, StrategyParameter, SignalType


class BollingerBandsStrategy(BaseStrategy):

    @property
    def name(self) -> str:
        return "bollinger_bands"

    @property
    def display_name(self) -> str:
        return "Bollinger Bands Breakout"

    @property
    def description(self) -> str:
        return (
            "Uses Bollinger Bands (SMA +/- standard deviation). "
            "Long entry when price breaks above the upper band, "
            "exit when it drops below the middle band (SMA)."
        )

    @property
    def parameters(self) -> List[StrategyParameter]:
        return [
            StrategyParameter("period", "Period", "int", 20, 5, 200, 1,
                              "SMA / standard deviation period"),
            StrategyParameter("std_dev", "Std Dev", "float", 2.0, 0.5, 5.0, 0.1,
                              "Standard deviation multiplier for bands"),
        ]

    def calculate(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        df.columns = df.columns.str.lower()

        period = self.get_param('period')
        std_dev = self.get_param('std_dev')

        df['bb_middle'] = df['close'].rolling(window=period).mean()
        df['bb_std'] = df['close'].rolling(window=period).std(ddof=0)
        df['bb_upper'] = df['bb_middle'] + (df['bb_std'] * std_dev)
        df['bb_lower'] = df['bb_middle'] - (df['bb_std'] * std_dev)

        df['prev_close'] = df['close'].shift(1)
        df['prev_upper'] = df['bb_upper'].shift(1)
        df['prev_middle'] = df['bb_middle'].shift(1)

        # Buy: Close crosses above upper band
        df['long_entry'] = (df['prev_close'] <= df['prev_upper']) & (df['close'] > df['bb_upper'])
        # Sell: Close crosses below middle band
        df['close_long'] = (df['prev_close'] >= df['prev_middle']) & (df['close'] < df['bb_middle'])

        df['signal'] = SignalType.NONE.value
        df.loc[df['long_entry'], 'signal'] = SignalType.LONG_ENTRY.value
        df.loc[df['close_long'], 'signal'] = SignalType.LONG_EXIT.value

        df.drop(['bb_std', 'prev_close', 'prev_upper', 'prev_middle', 'long_entry', 'close_long'],
                axis=1, inplace=True, errors='ignore')
        return df

    def _extract_indicators(self, last_row) -> Dict[str, float]:
        return {
            'bb_upper': float(last_row.get('bb_upper', 0)),
            'bb_middle': float(last_row.get('bb_middle', 0)),
            'bb_lower': float(last_row.get('bb_lower', 0)),
        }

    def _get_position_status(self, last_row) -> str:
        close = last_row['close']
        upper = last_row.get('bb_upper', 0)
        lower = last_row.get('bb_lower', 0)
        middle = last_row.get('bb_middle', 0)
        if close > upper:
            return 'above_upper'
        elif close < lower:
            return 'below_lower'
        elif close > middle:
            return 'above_middle'
        return 'below_middle'
