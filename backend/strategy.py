"""
Backward-compatibility shim.
Imports from the new strategies package for code that references the old module.
"""
from strategies.base import SignalType as Signal, SignalResult, StrategyParameter as StrategyParams
from strategies.gaussian_channel import GaussianChannelStrategy as GaussianChannel
