"""
Strategy Registry
Dynamic strategy loading and lookup for Portfolio Tools.
"""

from typing import Dict, List, Type

from strategies.base import BaseStrategy, StrategyParameter, SignalType, SignalResult
from strategies.gaussian_channel import GaussianChannelStrategy
from strategies.rsi_strategy import RSIStrategy
from strategies.macd_strategy import MACDStrategy
from strategies.bollinger_bands import BollingerBandsStrategy
from strategies.ema_crossover import EMACrossoverStrategy

# Registry of all available strategies
_STRATEGY_REGISTRY: Dict[str, Type[BaseStrategy]] = {}


def register_strategy(cls: Type[BaseStrategy]):
    """Register a strategy class in the global registry."""
    instance = cls.__new__(cls)
    _STRATEGY_REGISTRY[instance.name] = cls
    return cls


# Register built-in strategies
register_strategy(GaussianChannelStrategy)
register_strategy(RSIStrategy)
register_strategy(MACDStrategy)
register_strategy(BollingerBandsStrategy)
register_strategy(EMACrossoverStrategy)


def get_strategy(name: str, **kwargs) -> BaseStrategy:
    """Create a strategy instance by name with optional parameter overrides."""
    cls = _STRATEGY_REGISTRY.get(name)
    if cls is None:
        available = ", ".join(_STRATEGY_REGISTRY.keys())
        raise ValueError(
            f"Unknown strategy '{name}'. Available strategies: {available}"
        )
    return cls(**kwargs)


def get_available_strategies() -> List[dict]:
    """Return metadata for all registered strategies."""
    result = []
    for name, cls in _STRATEGY_REGISTRY.items():
        instance = cls()
        result.append(instance.info())
    return result


def get_strategy_names() -> List[str]:
    """Return list of registered strategy names."""
    return list(_STRATEGY_REGISTRY.keys())
