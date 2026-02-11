"""
RSI (Relative Strength Index) Strategy
Buy when RSI crosses above oversold level, sell when it crosses below overbought.
"""

import numpy as np
import pandas as pd
from typing import Dict, List

from strategies.base import BaseStrategy, StrategyParameter, SignalType


class RSIStrategy(BaseStrategy):

    @property
    def name(self) -> str:
        return "rsi"

    @property
    def display_name(self) -> str:
        return "RSI (Relative Strength Index)"

    @property
    def description(self) -> str:
        return (
            "Generates buy signals when RSI crosses above the oversold level "
            "and sell signals when RSI crosses below the overbought level."
        )

    @property
    def parameters(self) -> List[StrategyParameter]:
        return [
            StrategyParameter("period", "Period", "int", 14, 2, 200, 1,
                              "RSI calculation period"),
            StrategyParameter("overbought", "Overbought", "float", 70, 50, 100, 1,
                              "Overbought threshold"),
            StrategyParameter("oversold", "Oversold", "float", 30, 0, 50, 1,
                              "Oversold threshold"),
        ]

    @staticmethod
    def _calculate_rsi(close: pd.Series, period: int) -> pd.Series:
        delta = close.diff()
        gain = delta.where(delta > 0, 0.0)
        loss = (-delta).where(delta < 0, 0.0)

        avg_gain = gain.rolling(window=period, min_periods=period).mean()
        avg_loss = loss.rolling(window=period, min_periods=period).mean()

        # Use Wilder's smoothing after initial SMA
        for i in range(period, len(close)):
            avg_gain.iloc[i] = (avg_gain.iloc[i - 1] * (period - 1) + gain.iloc[i]) / period
            avg_loss.iloc[i] = (avg_loss.iloc[i - 1] * (period - 1) + loss.iloc[i]) / period

        rs = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + rs))
        return rsi

    def calculate(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        df.columns = df.columns.str.lower()

        period = self.get_param('period')
        overbought = self.get_param('overbought')
        oversold = self.get_param('oversold')

        df['rsi'] = self._calculate_rsi(df['close'], period)
        df['prev_rsi'] = df['rsi'].shift(1)

        # Buy: RSI crosses above oversold from below
        df['long_entry'] = (df['prev_rsi'] <= oversold) & (df['rsi'] > oversold)
        # Sell: RSI crosses below overbought from above
        df['close_long'] = (df['prev_rsi'] >= overbought) & (df['rsi'] < overbought)

        df['signal'] = SignalType.NONE.value
        df.loc[df['long_entry'], 'signal'] = SignalType.LONG_ENTRY.value
        df.loc[df['close_long'], 'signal'] = SignalType.LONG_EXIT.value

        df.drop(['prev_rsi', 'long_entry', 'close_long'], axis=1, inplace=True, errors='ignore')
        return df

    def _extract_indicators(self, last_row) -> Dict[str, float]:
        return {
            'rsi': float(last_row.get('rsi', 0)),
        }

    def _get_position_status(self, last_row) -> str:
        rsi = last_row.get('rsi', 50)
        if rsi >= self.get_param('overbought'):
            return 'overbought'
        elif rsi <= self.get_param('oversold'):
            return 'oversold'
        return 'neutral'
