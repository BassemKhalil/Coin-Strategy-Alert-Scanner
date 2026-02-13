"""
Scanner Service
Background service that monitors coins for trading signals using any registered strategy.
"""

import asyncio
import json
from datetime import datetime
from typing import Optional, List, Dict, Set, Callable
from dataclasses import dataclass, field
import logging

from strategies import get_strategy
from strategies.base import BaseStrategy, SignalType, SignalResult
from exchanges import Exchange, get_exchange_client, BaseExchangeClient, CoinInfo
from database import Database, Signal, Position, Trade, ExchangeSettings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class ScanConfig:
    """Configuration for the scanner"""
    exchanges: List[str] = None
    timeframes: List[str] = None
    quote_asset: str = "USDT"
    min_candles: int = 50
    scan_interval_seconds: int = 60
    strategy_name: str = "gaussian_channel"
    strategy_params: Dict = field(default_factory=dict)
    on_every_tick: bool = False

    def __post_init__(self):
        if self.exchanges is None:
            self.exchanges = ["binance"]
        if self.timeframes is None:
            self.timeframes = ["1d"]


class ScannerService:
    """
    Main scanner service that monitors for signals across exchanges and timeframes.

    Features:
    - Multi-exchange support (Binance, MEXC, ByBit, Coinbase, HyperLiquid)
    - Multi-timeframe scanning
    - Dynamic strategy selection
    - Auto-trading on signals
    - Real-time signal broadcasting via callbacks
    """

    def __init__(self, config: ScanConfig = None, db: Database = None):
        self.config = config or ScanConfig()
        self.db = db or Database()
        self.strategy: BaseStrategy = get_strategy(
            self.config.strategy_name, **self.config.strategy_params
        )

        self.clients: Dict[str, BaseExchangeClient] = {}
        self.symbols_cache: Dict[str, Dict[str, CoinInfo]] = {}
        self.running = False

        self.on_signal: Optional[Callable[[Signal], None]] = None
        self.on_trade: Optional[Callable[[Trade], None]] = None
        self.on_position_update: Optional[Callable[[Position], None]] = None
        self.on_log: Optional[Callable[[str], None]] = None

        self.triggered_symbols: Dict[str, Set[str]] = {}

    def _emit_log(self, message: str):
        """Emit a log message to both logger and callback."""
        logger.info(message)
        if self.on_log:
            try:
                self.on_log(message)
            except Exception:
                pass

    async def initialize(self):
        """Initialize exchange clients based on settings"""
        for exchange_name in self.config.exchanges:
            settings = self.db.get_exchange_settings(exchange_name)

            api_key = ""
            api_secret = ""
            testnet = True

            if settings:
                api_key = settings.api_key
                api_secret = settings.api_secret
                testnet = settings.testnet

            exchange = Exchange(exchange_name)
            client = get_exchange_client(exchange, api_key, api_secret, testnet)
            self.clients[exchange_name] = client

            try:
                self.symbols_cache[exchange_name] = await client.get_symbols(self.config.quote_asset)
                self._emit_log(f"Loaded {len(self.symbols_cache[exchange_name])} symbols from {exchange_name}")
            except Exception as e:
                logger.error(f"Failed to load symbols from {exchange_name}: {e}")
                self.symbols_cache[exchange_name] = {}

    async def close(self):
        for client in self.clients.values():
            await client.close()

    async def scan_symbol(self, exchange: str, symbol: str, timeframe: str) -> Optional[SignalResult]:
        client = self.clients.get(exchange)
        if not client:
            return None

        try:
            df = await client.get_ohlcv(symbol, timeframe, limit=1000)
            if df.empty or len(df) < self.config.min_candles:
                return None
            result = self.strategy.get_signal(df, symbol, timeframe,
                                               on_every_tick=self.config.on_every_tick)
            return result
        except Exception as e:
            logger.error(f"Error scanning {symbol} on {exchange}: {e}")
            return None

    async def scan_all(self) -> List[SignalResult]:
        """
        Scan all symbols across all configured exchanges and timeframes.
        Checks self.running between batches so it can be stopped mid-scan.
        """
        all_signals = []

        for exchange in self.config.exchanges:
            if not self.running:
                break

            symbols = self.symbols_cache.get(exchange, {})

            for timeframe in self.config.timeframes:
                if not self.running:
                    break

                symbol_list = list(symbols.keys())
                batch_size = 10

                self._emit_log(
                    f"Scanning {len(symbol_list)} symbols on {exchange} ({timeframe}) "
                    f"with strategy '{self.config.strategy_name}'"
                )

                for i in range(0, len(symbol_list), batch_size):
                    if not self.running:
                        logger.info("Scanner stop requested, aborting scan")
                        break

                    batch = symbol_list[i:i + batch_size]
                    progress = min(i + batch_size, len(symbol_list))
                    self._emit_log(
                        f"[{exchange}/{timeframe}] Scanning batch {progress}/{len(symbol_list)}"
                    )
                    tasks = [self.scan_symbol(exchange, symbol, timeframe) for symbol in batch]
                    results = await asyncio.gather(*tasks, return_exceptions=True)

                    for symbol, result in zip(batch, results):
                        if isinstance(result, SignalResult) and result.signal != SignalType.NONE:
                            result.symbol = symbol
                            all_signals.append(result)

                    if self.running:
                        await asyncio.sleep(0.5)

        return all_signals

    async def process_signal(self, result: SignalResult, exchange: str) -> Optional[Signal]:
        candle_time = datetime.fromisoformat(result.timestamp.replace('Z', '+00:00')) \
            if 'Z' in result.timestamp else datetime.fromisoformat(result.timestamp)

        if self.db.has_signal_for_candle(result.symbol, result.timeframe, candle_time):
            return None

        if result.signal.name != 'LONG_ENTRY':
            return None

        signal_category = "VIRGIN" if result.is_first_trigger else "ALL"

        signal = Signal(
            id=None, symbol=result.symbol, exchange=exchange,
            timeframe=result.timeframe, signal_type=result.signal.name,
            signal_category=signal_category, price=result.close,
            hband=result.hband, lband=result.lband,
            filter_value=result.filter_value,
            is_first_trigger=result.is_first_trigger,
            timestamp=datetime.now(), executed=False,
            strategy_name=self.config.strategy_name,
            indicator_data=json.dumps(result.indicator_values),
        )

        signal.id = self.db.add_signal(signal)

        self._emit_log(
            f"New {signal_category} signal ({self.config.strategy_name}): "
            f"{result.symbol} on {exchange} ({result.timeframe})"
        )

        if self.on_signal:
            try:
                self.on_signal(signal)
            except Exception as e:
                logger.error(f"Signal callback error: {e}")

        settings = self.db.get_exchange_settings(exchange)
        if settings and settings.enabled and settings.auto_trade:
            await self.execute_signal(signal, settings)

        return signal

    async def execute_signal(self, signal: Signal, settings: ExchangeSettings) -> Optional[Trade]:
        client = self.clients.get(signal.exchange)
        if not client:
            logger.error(f"No client for exchange {signal.exchange}")
            return None

        try:
            if signal.signal_type == 'LONG_ENTRY':
                order = await client.place_market_order(
                    symbol=signal.symbol, side='BUY',
                    quote_amount=settings.position_size_usdt
                )
                if order.success:
                    trade = Trade(
                        id=None, symbol=signal.symbol, exchange=signal.exchange,
                        side='BUY', quantity=order.quantity, price=order.price,
                        quote_amount=settings.position_size_usdt,
                        order_id=order.order_id, timeframe=signal.timeframe,
                        signal_type='ENTRY', timestamp=datetime.now()
                    )
                    trade.id = self.db.add_trade(trade)

                    position = Position(
                        id=None, symbol=signal.symbol, exchange=signal.exchange,
                        timeframe=signal.timeframe, quantity=order.quantity,
                        entry_price=order.price, entry_time=datetime.now()
                    )
                    position.id = self.db.add_position(position)
                    self.db.mark_signal_executed(signal.id)

                    logger.info(f"Executed BUY: {signal.symbol} @ {order.price}")
                    if self.on_trade:
                        self.on_trade(trade)
                    if self.on_position_update:
                        self.on_position_update(position)
                    return trade
                else:
                    logger.error(f"Order failed for {signal.symbol}: {order.error}")

            elif signal.signal_type == 'LONG_EXIT':
                position = self.db.get_position_by_symbol(
                    signal.symbol, signal.exchange, signal.timeframe
                )
                if position:
                    order = await client.place_market_order(
                        symbol=signal.symbol, side='SELL',
                        base_amount=position.quantity
                    )
                    if order.success:
                        trade = Trade(
                            id=None, symbol=signal.symbol, exchange=signal.exchange,
                            side='SELL', quantity=order.quantity, price=order.price,
                            quote_amount=order.quantity * order.price,
                            order_id=order.order_id, timeframe=signal.timeframe,
                            signal_type='EXIT', timestamp=datetime.now()
                        )
                        trade.id = self.db.add_trade(trade)

                        pnl = (order.price - position.entry_price) * position.quantity
                        pnl_pct = ((order.price / position.entry_price) - 1) * 100

                        self.db.close_position(position.id, order.price, datetime.now(), pnl, pnl_pct)
                        self.db.mark_signal_executed(signal.id)

                        logger.info(f"Executed SELL: {signal.symbol} @ {order.price}, PnL: {pnl:.2f}")
                        if self.on_trade:
                            self.on_trade(trade)
                        return trade
                    else:
                        logger.error(f"Order failed for {signal.symbol}: {order.error}")

        except Exception as e:
            logger.error(f"Error executing signal for {signal.symbol}: {e}")

        return None

    async def update_positions(self):
        positions = self.db.get_open_positions()
        for pos in positions:
            try:
                client = self.clients.get(pos.exchange)
                if client:
                    price = await client.get_ticker_price(pos.symbol)
                    if price > 0:
                        pos.update_unrealized(price)
                        self.db.update_position_price(
                            pos.id, pos.current_price,
                            pos.unrealized_pnl, pos.unrealized_pnl_pct
                        )
                        if self.on_position_update:
                            self.on_position_update(pos)
            except Exception as e:
                logger.error(f"Error updating position {pos.symbol}: {e}")

    async def run(self):
        self.running = True
        self._emit_log(f"Scanner starting with strategy '{self.config.strategy_name}'...")

        await self.initialize()

        while self.running:
            try:
                self._emit_log(f"Starting scan cycle at {datetime.now().strftime('%H:%M:%S')}")
                signals = await self.scan_all()
                self._emit_log(f"Scan complete. Found {len(signals)} active signals")

                for result in signals:
                    for exchange in self.config.exchanges:
                        if result.symbol in self.symbols_cache.get(exchange, {}):
                            await self.process_signal(result, exchange)
                            break

                await self.update_positions()

                self._emit_log(f"Waiting {self.config.scan_interval_seconds}s until next scan...")
                await asyncio.sleep(self.config.scan_interval_seconds)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Scanner error: {e}")
                await asyncio.sleep(10)

        await self.close()
        logger.info("Scanner stopped")

    def stop(self):
        self.running = False
