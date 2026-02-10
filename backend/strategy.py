"""
Gaussian Channel Strategy v3.1 - Core Logic
Ported from Pine Script v6 by @DonovanWall

Key change from v3.0: Uses cascaded EMA approximation for the Gaussian filter
instead of the complex recursive multi-pole filter. This provides better entries.
"""

import numpy as np
import pandas as pd
from typing import Tuple, Optional, Dict, Any
from dataclasses import dataclass, asdict
from enum import Enum


class Signal(Enum):
    NONE = 0
    LONG_ENTRY = 1
    LONG_EXIT = -1


@dataclass
class StrategyParams:
    """Strategy parameters matching Pine Script inputs"""
    poles: int = 4
    period: int = 144
    multiplier: float = 1.414
    reduced_lag: bool = False
    fast_response: bool = False
    
    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class SignalResult:
    """Result from signal calculation"""
    symbol: str
    timeframe: str
    signal: Signal
    close: float
    filter_value: float
    hband: float
    lband: float
    position_status: str  # 'above_band', 'below_band', 'in_channel'
    timestamp: str
    is_first_trigger: bool = False
    total_historical_triggers: int = 0
    
    def to_dict(self) -> dict:
        d = asdict(self)
        d['signal'] = self.signal.value
        d['signal_name'] = self.signal.name
        return d


class GaussianChannel:
    """
    Gaussian Channel Strategy v3.1
    
    Uses cascaded EMA approximation for the Gaussian filter.
    The filter is created by applying EMA multiple times based on poles count.
    """
    
    def __init__(self, params: Optional[StrategyParams] = None):
        self.params = params or StrategyParams()
        self._validate_params()
    
    def _validate_params(self):
        if not 1 <= self.params.poles <= 9:
            raise ValueError("Poles must be between 1 and 9")
        if self.params.period < 2:
            raise ValueError("Period must be at least 2")
    
    def _calculate_alpha(self) -> float:
        """
        Calculate alpha for the Gaussian filter.
        
        Formula from Pine Script v3.1:
        pi = math.asin(1) * 2
        beta = (1 - math.cos(2 * pi / period)) / (math.pow(1.414, 2/poles) - 1)
        alpha = -beta + math.sqrt(beta * beta + 2 * beta)
        """
        poles = self.params.poles
        period = self.params.period
        
        pi = np.pi  # Same as math.asin(1) * 2
        beta = (1 - np.cos(2 * pi / period)) / (np.power(1.414, 2 / poles) - 1)
        alpha = -beta + np.sqrt(beta * beta + 2 * beta)
        
        return alpha
    
    def _ema(self, data: np.ndarray, period: int) -> np.ndarray:
        """
        Calculate Exponential Moving Average.
        
        EMA formula: EMA[i] = alpha * data[i] + (1 - alpha) * EMA[i-1]
        where alpha = 2 / (period + 1)
        """
        if period < 1:
            period = 1
            
        alpha = 2.0 / (period + 1)
        ema = np.zeros(len(data))
        ema[0] = data[0]
        
        for i in range(1, len(data)):
            ema[i] = alpha * data[i] + (1 - alpha) * ema[i - 1]
        
        return ema
    
    def _gaussian_filter(self, data: np.ndarray, alpha: float, poles: int) -> np.ndarray:
        """
        Apply Gaussian filter using cascaded EMAs.
        
        From Pine Script v3.1:
        gaussianFilter(data, a, p) =>
            ema1 = ta.ema(data, int(2/a))
            result = ema1
            if p >= 2
                result := ta.ema(result, int(2/a))
            if p >= 3
                result := ta.ema(result, int(2/a))
            if p >= 4
                result := ta.ema(result, int(2/a))
            result
        
        The EMA period is int(2/alpha).
        Apply EMA cascaded up to 'poles' times (max 4 in the Pine Script).
        """
        # Calculate EMA period from alpha
        ema_period = max(1, int(2 / alpha))
        
        # Apply first EMA
        result = self._ema(data, ema_period)
        
        # Apply cascaded EMAs based on poles (up to 4 as in Pine Script)
        if poles >= 2:
            result = self._ema(result, ema_period)
        if poles >= 3:
            result = self._ema(result, ema_period)
        if poles >= 4:
            result = self._ema(result, ema_period)
        
        return result
    
    def calculate(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate Gaussian Channel indicator values on OHLCV data.
        
        Args:
            df: DataFrame with columns: open, high, low, close, volume
                Index should be datetime
        
        Returns:
            DataFrame with added columns:
                - hlc3: Source data (high + low + close) / 3
                - true_range: True range values
                - filter: The Gaussian filter line
                - hband: Upper band (filter + filtered_tr * multiplier)
                - lband: Lower band (filter - filtered_tr * multiplier)
                - signal: 1 for long entry, -1 for close, 0 for hold
        """
        df = df.copy()
        df.columns = df.columns.str.lower()
        
        # Calculate source: hlc3 = (high + low + close) / 3
        df['hlc3'] = (df['high'] + df['low'] + df['close']) / 3
        
        # Calculate True Range
        df['prev_close'] = df['close'].shift(1)
        df['true_range'] = np.maximum(
            df['high'] - df['low'],
            np.maximum(
                np.abs(df['high'] - df['prev_close']),
                np.abs(df['low'] - df['prev_close'])
            )
        )
        df.loc[df.index[0], 'true_range'] = df['high'].iloc[0] - df['low'].iloc[0]
        
        # Get alpha
        alpha = self._calculate_alpha()
        poles = self.params.poles
        period = self.params.period
        
        # Apply lag reduction if enabled
        if self.params.reduced_lag:
            lag = int((period - 1) / (2 * poles))
            src_lagged = df['hlc3'].shift(lag).fillna(df['hlc3'])
            srcdata = (df['hlc3'] + (df['hlc3'] - src_lagged)).values
            
            tr_lagged = df['true_range'].shift(lag).fillna(df['true_range'])
            trdata = (df['true_range'] + (df['true_range'] - tr_lagged)).values
        else:
            srcdata = df['hlc3'].values
            trdata = df['true_range'].values
        
        # Apply Gaussian filter (cascaded EMAs)
        filt = self._gaussian_filter(srcdata, alpha, poles)
        filttr = self._gaussian_filter(trdata, alpha, poles)
        
        # Fast mode: average with single pole filter
        if self.params.fast_response:
            filt1 = self._gaussian_filter(srcdata, alpha, 1)
            filttr1 = self._gaussian_filter(trdata, alpha, 1)
            filt = (filt + filt1) / 2
            filttr = (filttr + filttr1) / 2
        
        # Calculate bands
        df['filter'] = filt
        df['hband'] = filt + filttr * self.params.multiplier
        df['lband'] = filt - filttr * self.params.multiplier
        
        # Generate trading signals
        # Long entry: close crosses ABOVE upper band (hband)
        # Exit: close crosses BELOW upper band (hband)
        df['prev_close_price'] = df['close'].shift(1)
        df['prev_hband'] = df['hband'].shift(1)
        
        # Crossover: previous close <= previous hband AND current close > current hband
        df['long_entry'] = (df['prev_close_price'] <= df['prev_hband']) & (df['close'] > df['hband'])
        
        # Crossunder: previous close >= previous hband AND current close < current hband
        df['close_long'] = (df['prev_close_price'] >= df['prev_hband']) & (df['close'] < df['hband'])
        
        # Signal column
        df['signal'] = Signal.NONE.value
        df.loc[df['long_entry'], 'signal'] = Signal.LONG_ENTRY.value
        df.loc[df['close_long'], 'signal'] = Signal.LONG_EXIT.value
        
        # Clean up temporary columns
        df.drop(['prev_close', 'prev_close_price', 'prev_hband', 'long_entry', 'close_long'], 
                axis=1, inplace=True, errors='ignore')
        
        return df
    
    def get_signal(self, df: pd.DataFrame, symbol: str, timeframe: str) -> SignalResult:
        """Get current signal for a symbol"""
        result = self.calculate(df)
        last = result.iloc[-1]
        
        if last['close'] > last['hband']:
            position_status = 'above_band'
        elif last['close'] < last['lband']:
            position_status = 'below_band'
        else:
            position_status = 'in_channel'
        
        long_entries = result[result['signal'] == Signal.LONG_ENTRY.value]
        total_triggers = len(long_entries)
        is_first = (int(last['signal']) == Signal.LONG_ENTRY.value) and (total_triggers == 1)
        
        return SignalResult(
            symbol=symbol,
            timeframe=timeframe,
            signal=Signal(int(last['signal'])),
            close=float(last['close']),
            filter_value=float(last['filter']),
            hband=float(last['hband']),
            lband=float(last['lband']),
            position_status=position_status,
            timestamp=str(result.index[-1]),
            is_first_trigger=is_first,
            total_historical_triggers=total_triggers
        )
