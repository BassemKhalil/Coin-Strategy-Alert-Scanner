"""
Gaussian Channel Strategy v3.1
Ported from Pine Script v6 by @DonovanWall

Uses recursive multi-pole IIR Gaussian filter matching TradingView's
Pine Script implementation with binomial coefficient feedback terms.
"""

import numpy as np
import pandas as pd
from math import comb
from typing import Dict, List

from strategies.base import BaseStrategy, StrategyParameter, SignalType


class GaussianChannelStrategy(BaseStrategy):

    @property
    def name(self) -> str:
        return "gaussian_channel"

    @property
    def display_name(self) -> str:
        return "Gaussian Channel v3.1"

    @property
    def description(self) -> str:
        return (
            "Recursive multi-pole Gaussian filter with upper/lower bands. "
            "Long entry when price crosses above the upper band, "
            "exit when it crosses below."
        )

    @property
    def parameters(self) -> List[StrategyParameter]:
        return [
            StrategyParameter("poles", "Poles", "int", 4, 1, 9, 1,
                              "Number of poles (higher = smoother)"),
            StrategyParameter("period", "Period", "int", 144, 2, 999, 1,
                              "Sampling period"),
            StrategyParameter("multiplier", "Multiplier", "float", 1.414,
                              0.1, 10.0, 0.001, "Band width multiplier"),
            StrategyParameter("reduced_lag", "Reduced Lag", "bool", False,
                              description="Enable lag reduction"),
            StrategyParameter("fast_response", "Fast Response", "bool", False,
                              description="Average with single-pole filter"),
        ]

    def _validate_params(self):
        super()._validate_params()
        poles = self.get_param('poles')
        period = self.get_param('period')
        if not 1 <= poles <= 9:
            raise ValueError("Poles must be between 1 and 9")
        if period < 2:
            raise ValueError("Period must be at least 2")

    def _calculate_alpha(self) -> float:
        poles = self.get_param('poles')
        period = self.get_param('period')
        pi = np.pi
        beta = (1 - np.cos(2 * pi / period)) / (np.power(1.414, 2 / poles) - 1)
        alpha = -beta + np.sqrt(beta * beta + 2 * beta)
        return alpha

    @staticmethod
    def _gaussian_filter(data: np.ndarray, alpha: float, poles: int) -> np.ndarray:
        """
        Recursive multi-pole Gaussian filter matching TradingView Pine Script.

        For p poles the IIR formula is:
          filt[i] = α^p · src[i]
                  + Σ(k=1..p) [(-1)^(k+1) · C(p,k) · (1-α)^k · filt[i-k]]

        where C(p,k) is the binomial coefficient. Previous values that fall
        before the start of the array are treated as 0 (matching Pine's nz()).
        """
        p = min(poles, 9)
        n = len(data)
        filt = np.zeros(n)

        alpha_p = alpha ** p
        one_minus_alpha = 1.0 - alpha

        # Precompute feedback coefficients: (-1)^(k+1) * C(p,k) * (1-α)^k
        coeffs = []
        for k in range(1, p + 1):
            sign = (-1) ** (k + 1)
            coeffs.append(sign * comb(p, k) * (one_minus_alpha ** k))

        for i in range(n):
            val = alpha_p * data[i]
            for k_idx, c in enumerate(coeffs):
                j = i - (k_idx + 1)
                if j >= 0:
                    val += c * filt[j]
            filt[i] = val

        return filt

    def calculate(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        df.columns = df.columns.str.lower()

        df['hlc3'] = (df['high'] + df['low'] + df['close']) / 3

        df['prev_close'] = df['close'].shift(1)
        df['true_range'] = np.maximum(
            df['high'] - df['low'],
            np.maximum(
                np.abs(df['high'] - df['prev_close']),
                np.abs(df['low'] - df['prev_close'])
            )
        )
        df.loc[df.index[0], 'true_range'] = df['high'].iloc[0] - df['low'].iloc[0]

        alpha = self._calculate_alpha()
        poles = self.get_param('poles')
        period = self.get_param('period')

        if self.get_param('reduced_lag'):
            lag = int((period - 1) / (2 * poles))
            src_lagged = df['hlc3'].shift(lag).fillna(df['hlc3'])
            srcdata = (df['hlc3'] + (df['hlc3'] - src_lagged)).values
            tr_lagged = df['true_range'].shift(lag).fillna(df['true_range'])
            trdata = (df['true_range'] + (df['true_range'] - tr_lagged)).values
        else:
            srcdata = df['hlc3'].values
            trdata = df['true_range'].values

        filt = self._gaussian_filter(srcdata, alpha, poles)
        filttr = self._gaussian_filter(trdata, alpha, poles)

        if self.get_param('fast_response'):
            filt1 = self._gaussian_filter(srcdata, alpha, 1)
            filttr1 = self._gaussian_filter(trdata, alpha, 1)
            filt = (filt + filt1) / 2
            filttr = (filttr + filttr1) / 2

        multiplier = self.get_param('multiplier')
        df['filter'] = filt
        df['hband'] = filt + filttr * multiplier
        df['lband'] = filt - filttr * multiplier

        df['prev_close_price'] = df['close'].shift(1)
        df['prev_hband'] = df['hband'].shift(1)

        df['long_entry'] = (df['prev_close_price'] <= df['prev_hband']) & (df['close'] > df['hband'])
        df['close_long'] = (df['prev_close_price'] >= df['prev_hband']) & (df['close'] < df['hband'])

        df['signal'] = SignalType.NONE.value
        df.loc[df['long_entry'], 'signal'] = SignalType.LONG_ENTRY.value
        df.loc[df['close_long'], 'signal'] = SignalType.LONG_EXIT.value

        df.drop(['prev_close', 'prev_close_price', 'prev_hband', 'long_entry', 'close_long'],
                axis=1, inplace=True, errors='ignore')
        return df

    def _extract_indicators(self, last_row) -> Dict[str, float]:
        return {
            'filter': float(last_row.get('filter', 0)),
            'hband': float(last_row.get('hband', 0)),
            'lband': float(last_row.get('lband', 0)),
        }

    def _get_position_status(self, last_row) -> str:
        close = last_row['close']
        hband = last_row.get('hband', 0)
        lband = last_row.get('lband', 0)
        if close > hband:
            return 'above_band'
        elif close < lband:
            return 'below_band'
        return 'in_channel'
