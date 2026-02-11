"""
Multi-Exchange Client
Supports Binance, MEXC, ByBit, Coinbase, and HyperLiquid with unified interface.
All exchange clients implement a common BaseExchangeClient ABC.
"""

import asyncio
import json
import pandas as pd
import numpy as np
import time
import hmac
import hashlib
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
from dataclasses import dataclass
from abc import ABC, abstractmethod
from enum import Enum
import aiohttp
import asyncio
import json


class Exchange(Enum):
    BINANCE = "binance"
    MEXC = "mexc"
    BYBIT = "bybit"
    COINBASE = "coinbase"
    HYPERLIQUID = "hyperliquid"


@dataclass
class CoinInfo:
    symbol: str
    base_asset: str
    quote_asset: str
    status: str = "TRADING"
    min_qty: float = 0.0
    step_size: float = 0.0
    min_notional: float = 0.0


@dataclass
class OrderResult:
    success: bool
    order_id: Optional[str] = None
    symbol: str = ""
    side: str = ""
    quantity: float = 0.0
    price: float = 0.0
    status: str = ""
    error: Optional[str] = None
    raw_response: Optional[dict] = None


@dataclass
class Position:
    symbol: str
    quantity: float
    entry_price: float
    current_price: float
    unrealized_pnl: float
    unrealized_pnl_pct: float
    entry_time: datetime


class BaseExchangeClient(ABC):
    """Abstract base class for exchange clients"""

    def __init__(self, api_key: str = "", api_secret: str = "", testnet: bool = False):
        self.api_key = api_key
        self.api_secret = api_secret
        self.testnet = testnet
        self._session: Optional[aiohttp.ClientSession] = None

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            timeout = aiohttp.ClientTimeout(total=30)
            self._session = aiohttp.ClientSession(timeout=timeout)
        return self._session

    async def close(self):
        if self._session and not self._session.closed:
            await self._session.close()

    @abstractmethod
    async def get_symbols(self, quote_asset: str = "USDT") -> Dict[str, CoinInfo]:
        pass

    @abstractmethod
    async def get_ohlcv(self, symbol: str, interval: str, limit: int) -> pd.DataFrame:
        pass

    @abstractmethod
    async def get_ticker_price(self, symbol: str) -> float:
        pass

    @abstractmethod
    async def place_market_order(self, symbol: str, side: str, quote_amount: float) -> OrderResult:
        pass

    @abstractmethod
    async def get_balances(self) -> Dict[str, float]:
        pass


class BinanceClient(BaseExchangeClient):
    """Binance exchange client"""
    
    INTERVALS = {
        "1m": "1m", "5m": "5m", "15m": "15m", "30m": "30m",
        "1h": "1h", "4h": "4h", "1d": "1d", "1w": "1w"
    }
    
    def __init__(self, api_key: str = "", api_secret: str = "", testnet: bool = False):
        super().__init__(api_key, api_secret, testnet)
        if testnet:
            self.base_url = "https://testnet.binance.vision"
        else:
            self.base_url = "https://api.binance.com"
    
    def _sign(self, params: dict) -> dict:
        params['timestamp'] = int(time.time() * 1000)
        query_string = '&'.join([f"{k}={v}" for k, v in params.items()])
        signature = hmac.new(
            self.api_secret.encode('utf-8'),
            query_string.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()
        params['signature'] = signature
        return params
    
    async def _request(self, method: str, endpoint: str, params: dict = None, signed: bool = False) -> dict:
        session = await self._get_session()
        params = params or {}
        
        headers = {}
        if self.api_key:
            headers['X-MBX-APIKEY'] = self.api_key
        
        if signed:
            params = self._sign(params)
        
        url = f"{self.base_url}{endpoint}"
        
        try:
            if method == 'GET':
                async with session.get(url, params=params, headers=headers) as resp:
                    return await resp.json()
            elif method == 'POST':
                async with session.post(url, params=params, headers=headers) as resp:
                    return await resp.json()
        except Exception as e:
            return {"error": str(e)}
    
    async def get_symbols(self, quote_asset: str = "USDT") -> Dict[str, CoinInfo]:
        data = await self._request('GET', '/api/v3/exchangeInfo')
        symbols = {}
        
        if 'symbols' not in data:
            return symbols
        
        for s in data['symbols']:
            if s['quoteAsset'] == quote_asset and s['status'] == 'TRADING':
                min_qty = 0.0
                step_size = 0.0
                min_notional = 0.0
                
                for f in s.get('filters', []):
                    if f['filterType'] == 'LOT_SIZE':
                        min_qty = float(f['minQty'])
                        step_size = float(f['stepSize'])
                    elif f['filterType'] == 'NOTIONAL':
                        min_notional = float(f.get('minNotional', 0))
                
                symbols[s['symbol']] = CoinInfo(
                    symbol=s['symbol'],
                    base_asset=s['baseAsset'],
                    quote_asset=s['quoteAsset'],
                    status=s['status'],
                    min_qty=min_qty,
                    step_size=step_size,
                    min_notional=min_notional
                )
        
        return symbols
    
    async def get_ohlcv(self, symbol: str, interval: str = "1d", limit: int = 500) -> pd.DataFrame:
        params = {
            "symbol": symbol,
            "interval": self.INTERVALS.get(interval, interval),
            "limit": min(limit, 1000)
        }
        
        data = await self._request('GET', '/api/v3/klines', params)
        
        if not data or 'error' in data or not isinstance(data, list):
            return pd.DataFrame()
        
        df = pd.DataFrame(data, columns=[
            'open_time', 'open', 'high', 'low', 'close', 'volume',
            'close_time', 'quote_volume', 'trades', 'taker_buy_base',
            'taker_buy_quote', 'ignore'
        ])
        
        df['open_time'] = pd.to_datetime(df['open_time'], unit='ms')
        df.set_index('open_time', inplace=True)
        
        for col in ['open', 'high', 'low', 'close', 'volume']:
            df[col] = df[col].astype(float)
        
        return df[['open', 'high', 'low', 'close', 'volume']]
    
    async def get_ticker_price(self, symbol: str) -> float:
        data = await self._request('GET', '/api/v3/ticker/price', {'symbol': symbol})
        return float(data.get('price', 0))
    
    async def place_market_order(self, symbol: str, side: str, quote_amount: float = None, base_amount: float = None) -> OrderResult:
        params = {
            'symbol': symbol,
            'side': side.upper(),
            'type': 'MARKET',
        }
        
        if quote_amount:
            params['quoteOrderQty'] = quote_amount
        elif base_amount:
            params['quantity'] = base_amount
        else:
            return OrderResult(success=False, error="Must specify quote_amount or base_amount")
        
        data = await self._request('POST', '/api/v3/order', params, signed=True)
        
        if 'orderId' in data:
            fills = data.get('fills', [])
            avg_price = 0
            if fills:
                total_qty = sum(float(f['qty']) for f in fills)
                avg_price = sum(float(f['price']) * float(f['qty']) for f in fills) / total_qty if total_qty > 0 else 0
            
            return OrderResult(
                success=True,
                order_id=str(data['orderId']),
                symbol=symbol,
                side=side,
                quantity=float(data.get('executedQty', 0)),
                price=avg_price,
                status=data.get('status', ''),
                raw_response=data
            )
        else:
            return OrderResult(
                success=False,
                error=data.get('msg', str(data)),
                raw_response=data
            )
    
    async def get_balances(self) -> Dict[str, float]:
        data = await self._request('GET', '/api/v3/account', signed=True)
        balances = {}
        
        if 'balances' in data:
            for b in data['balances']:
                free = float(b['free'])
                if free > 0:
                    balances[b['asset']] = free
        
        return balances


class MEXCClient(BaseExchangeClient):
    """MEXC exchange client"""
    
    INTERVALS = {
        "1m": "1m", "5m": "5m", "15m": "15m", "30m": "30m",
        "1h": "60m", "4h": "4h", "1d": "1d", "1w": "1W"
    }
    
    def __init__(self, api_key: str = "", api_secret: str = "", testnet: bool = False):
        super().__init__(api_key, api_secret, testnet)
        self.base_url = "https://api.mexc.com"
    
    def _sign(self, params: dict) -> dict:
        params['timestamp'] = int(time.time() * 1000)
        query_string = '&'.join([f"{k}={v}" for k, v in sorted(params.items())])
        signature = hmac.new(
            self.api_secret.encode('utf-8'),
            query_string.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()
        params['signature'] = signature
        return params
    
    async def _request(self, method: str, endpoint: str, params: dict = None, signed: bool = False) -> dict:
        session = await self._get_session()
        params = params or {}
        
        headers = {'Content-Type': 'application/json'}
        if self.api_key:
            headers['X-MEXC-APIKEY'] = self.api_key
        
        if signed:
            params = self._sign(params)
        
        url = f"{self.base_url}{endpoint}"
        
        try:
            if method == 'GET':
                async with session.get(url, params=params, headers=headers) as resp:
                    return await resp.json()
            elif method == 'POST':
                async with session.post(url, params=params, headers=headers) as resp:
                    return await resp.json()
        except Exception as e:
            return {"error": str(e)}
    
    async def get_symbols(self, quote_asset: str = "USDT") -> Dict[str, CoinInfo]:
        data = await self._request('GET', '/api/v3/exchangeInfo')
        symbols = {}
        
        if 'symbols' not in data:
            return symbols
        
        for s in data['symbols']:
            quote_match = s.get('quoteAsset') == quote_asset
            # MEXC v3 uses status "1" for active, may also use "ENABLED"
            status_ok = s.get('status') in ('ENABLED', '1', 'TRADING')
            spot_ok = s.get('isSpotTradingAllowed', True)
            if quote_match and status_ok and spot_ok:
                symbols[s['symbol']] = CoinInfo(
                    symbol=s['symbol'],
                    base_asset=s['baseAsset'],
                    quote_asset=s['quoteAsset'],
                    status=s['status']
                )

        return symbols
    
    async def get_ohlcv(self, symbol: str, interval: str = "1d", limit: int = 500) -> pd.DataFrame:
        params = {
            "symbol": symbol,
            "interval": self.INTERVALS.get(interval, interval),
            "limit": min(limit, 1000)
        }
        
        data = await self._request('GET', '/api/v3/klines', params)
        
        if not data or 'error' in data or not isinstance(data, list):
            return pd.DataFrame()
        
        df = pd.DataFrame(data, columns=[
            'open_time', 'open', 'high', 'low', 'close', 'volume',
            'close_time', 'quote_volume', 'trades', 'taker_buy_base',
            'taker_buy_quote', 'ignore'
        ])
        
        df['open_time'] = pd.to_datetime(df['open_time'], unit='ms')
        df.set_index('open_time', inplace=True)
        
        for col in ['open', 'high', 'low', 'close', 'volume']:
            df[col] = df[col].astype(float)
        
        return df[['open', 'high', 'low', 'close', 'volume']]
    
    async def get_ticker_price(self, symbol: str) -> float:
        data = await self._request('GET', '/api/v3/ticker/price', {'symbol': symbol})
        return float(data.get('price', 0))
    
    async def place_market_order(self, symbol: str, side: str, quote_amount: float = None, base_amount: float = None) -> OrderResult:
        params = {
            'symbol': symbol,
            'side': side.upper(),
            'type': 'MARKET',
        }
        
        if quote_amount:
            params['quoteOrderQty'] = quote_amount
        elif base_amount:
            params['quantity'] = base_amount
        else:
            return OrderResult(success=False, error="Must specify quote_amount or base_amount")
        
        data = await self._request('POST', '/api/v3/order', params, signed=True)
        
        if 'orderId' in data:
            return OrderResult(
                success=True,
                order_id=str(data['orderId']),
                symbol=symbol,
                side=side,
                quantity=float(data.get('executedQty', 0)),
                price=float(data.get('price', 0)),
                status=data.get('status', ''),
                raw_response=data
            )
        else:
            return OrderResult(
                success=False,
                error=data.get('msg', str(data)),
                raw_response=data
            )
    
    async def get_balances(self) -> Dict[str, float]:
        data = await self._request('GET', '/api/v3/account', signed=True)
        balances = {}
        
        if 'balances' in data:
            for b in data['balances']:
                free = float(b['free'])
                if free > 0:
                    balances[b['asset']] = free
        
        return balances


class ByBitClient(BaseExchangeClient):
    """ByBit exchange client (v5 API)"""

    INTERVALS = {
        "1m": "1", "5m": "5", "15m": "15", "30m": "30",
        "1h": "60", "4h": "240", "1d": "D", "1w": "W"
    }

    def __init__(self, api_key: str = "", api_secret: str = "", testnet: bool = False):
        super().__init__(api_key, api_secret, testnet)
        if testnet:
            self.base_url = "https://api-testnet.bybit.com"
        else:
            self.base_url = "https://api.bybit.com"
        self.recv_window = "5000"

    def _sign_v5(self, timestamp: str, payload: str) -> str:
        """ByBit v5 signing: HMAC-SHA256 of timestamp + apiKey + recvWindow + payload"""
        sign_str = timestamp + self.api_key + self.recv_window + payload
        return hmac.new(
            self.api_secret.encode('utf-8'),
            sign_str.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()

    async def _request(self, method: str, endpoint: str, params: dict = None, signed: bool = False) -> dict:
        session = await self._get_session()
        params = params or {}

        timestamp = str(int(time.time() * 1000))
        headers = {'Content-Type': 'application/json'}

        if signed and self.api_key:
            if method == 'GET':
                query_string = '&'.join([f"{k}={v}" for k, v in params.items()])
                signature = self._sign_v5(timestamp, query_string)
            else:
                payload = json.dumps(params)
                signature = self._sign_v5(timestamp, payload)

            headers.update({
                'X-BAPI-API-KEY': self.api_key,
                'X-BAPI-SIGN': signature,
                'X-BAPI-TIMESTAMP': timestamp,
                'X-BAPI-RECV-WINDOW': self.recv_window,
            })

        url = f"{self.base_url}{endpoint}"

        try:
            if method == 'GET':
                async with session.get(url, params=params, headers=headers) as resp:
                    data = await resp.json()
                    if data.get('retCode', 0) != 0:
                        return {"error": data.get('retMsg', 'Unknown ByBit error')}
                    return data.get('result', data)
            elif method == 'POST':
                async with session.post(url, json=params, headers=headers) as resp:
                    data = await resp.json()
                    if data.get('retCode', 0) != 0:
                        return {"error": data.get('retMsg', 'Unknown ByBit error')}
                    return data.get('result', data)
        except asyncio.TimeoutError:
            return {"error": "Connection to ByBit timed out. Please try again."}
        except aiohttp.ClientError as e:
            return {"error": f"Network error connecting to ByBit: {e}"}
        except Exception as e:
            return {"error": str(e)}
    
    async def get_symbols(self, quote_asset: str = "USDT") -> Dict[str, CoinInfo]:
        data = await self._request('GET', '/v5/market/instruments-info', {'category': 'spot'})
        symbols = {}
        
        if not data or 'list' not in data:
            return symbols
        
        for s in data['list']:
            if s.get('quoteCoin') == quote_asset and s.get('status') == 'Trading':
                symbols[s['symbol']] = CoinInfo(
                    symbol=s['symbol'],
                    base_asset=s['baseCoin'],
                    quote_asset=s['quoteCoin'],
                    status=s['status']
                )
        
        return symbols
    
    async def get_ohlcv(self, symbol: str, interval: str = "1d", limit: int = 500) -> pd.DataFrame:
        params = {
            "category": "spot",
            "symbol": symbol,
            "interval": self.INTERVALS.get(interval, "D"),
            "limit": min(limit, 1000)
        }
        
        data = await self._request('GET', '/v5/market/kline', params)
        
        if not data or 'list' not in data:
            return pd.DataFrame()
        
        # ByBit returns newest first, so reverse
        rows = list(reversed(data['list']))
        
        df = pd.DataFrame(rows, columns=[
            'open_time', 'open', 'high', 'low', 'close', 'volume', 'turnover'
        ])
        
        df['open_time'] = pd.to_datetime(df['open_time'].astype(int), unit='ms')
        df.set_index('open_time', inplace=True)
        
        for col in ['open', 'high', 'low', 'close', 'volume']:
            df[col] = df[col].astype(float)
        
        return df[['open', 'high', 'low', 'close', 'volume']]
    
    async def get_ticker_price(self, symbol: str) -> float:
        data = await self._request('GET', '/v5/market/tickers', {'category': 'spot', 'symbol': symbol})
        if data and 'list' in data and len(data['list']) > 0:
            return float(data['list'][0].get('lastPrice', 0))
        return 0
    
    async def place_market_order(self, symbol: str, side: str, quote_amount: float = None, base_amount: float = None) -> OrderResult:
        params = {
            'category': 'spot',
            'symbol': symbol,
            'side': side.capitalize(),
            'orderType': 'Market',
        }
        
        if quote_amount:
            params['marketUnit'] = 'quoteCoin'
            params['qty'] = str(quote_amount)
        elif base_amount:
            params['marketUnit'] = 'baseCoin'
            params['qty'] = str(base_amount)
        else:
            return OrderResult(success=False, error="Must specify quote_amount or base_amount")
        
        data = await self._request('POST', '/v5/order/create', params, signed=True)
        
        if data and 'orderId' in data:
            return OrderResult(
                success=True,
                order_id=data['orderId'],
                symbol=symbol,
                side=side,
                quantity=float(data.get('qty', 0)),
                price=float(data.get('avgPrice', 0)),
                status=data.get('orderStatus', ''),
                raw_response=data
            )
        return OrderResult(success=False, error=str(data), raw_response=data)
    
    async def get_balances(self) -> Dict[str, float]:
        data = await self._request('GET', '/v5/account/wallet-balance', {'accountType': 'UNIFIED'}, signed=True)
        balances = {}
        
        if data and 'list' in data:
            for account in data['list']:
                for coin in account.get('coin', []):
                    free = float(coin.get('availableToWithdraw', 0))
                    if free > 0:
                        balances[coin['coin']] = free
        
        return balances


class CoinbaseClient(BaseExchangeClient):
    """Coinbase exchange client (Advanced Trade API)"""
    
    INTERVALS = {
        "1m": "ONE_MINUTE", "5m": "FIVE_MINUTE", "15m": "FIFTEEN_MINUTE",
        "30m": "THIRTY_MINUTE", "1h": "ONE_HOUR", "4h": "FOUR_HOUR",
        "1d": "ONE_DAY", "1w": "ONE_WEEK"
    }
    
    def __init__(self, api_key: str = "", api_secret: str = "", testnet: bool = False):
        super().__init__(api_key, api_secret, testnet)
        self.base_url = "https://api.coinbase.com"
    
    def _sign(self, method: str, path: str, body: str = "") -> dict:
        timestamp = str(int(time.time()))
        message = timestamp + method + path + body
        signature = hmac.new(
            self.api_secret.encode('utf-8'),
            message.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()
        
        return {
            'CB-ACCESS-KEY': self.api_key,
            'CB-ACCESS-SIGN': signature,
            'CB-ACCESS-TIMESTAMP': timestamp,
            'Content-Type': 'application/json'
        }
    
    async def _request(self, method: str, endpoint: str, params: dict = None, signed: bool = False) -> dict:
        session = await self._get_session()
        url = f"{self.base_url}{endpoint}"
        
        headers = {'Content-Type': 'application/json'}
        body = ""
        
        if signed and self.api_key:
            if method == 'POST' and params:
                body = json.dumps(params)
            headers = self._sign(method, endpoint, body)
        
        try:
            if method == 'GET':
                async with session.get(url, params=params, headers=headers) as resp:
                    return await resp.json()
            elif method == 'POST':
                async with session.post(url, data=body, headers=headers) as resp:
                    return await resp.json()
        except Exception as e:
            return {"error": str(e)}
    
    async def get_symbols(self, quote_asset: str = "USDT") -> Dict[str, CoinInfo]:
        # Coinbase uses USD primarily, map USDT requests to USD
        quote = "USD" if quote_asset == "USDT" else quote_asset
        symbols = {}

        # Try public Exchange API first (no auth required)
        session = await self._get_session()
        try:
            async with session.get("https://api.exchange.coinbase.com/products") as resp:
                if resp.status == 200:
                    products = await resp.json()
                    for s in products:
                        if s.get('quote_currency') == quote and s.get('status') == 'online':
                            symbol = s['id'].replace('-', '')
                            symbols[symbol] = CoinInfo(
                                symbol=symbol,
                                base_asset=s['base_currency'],
                                quote_asset=s['quote_currency'],
                                status=s['status']
                            )
                    return symbols
        except Exception:
            pass

        # Fallback: try authenticated brokerage API
        data = await self._request('GET', '/api/v3/brokerage/products')

        if not data or 'products' not in data:
            return symbols

        for s in data['products']:
            if s.get('quote_currency_id') == quote and s.get('status') == 'online':
                symbol = s['product_id'].replace('-', '')
                symbols[symbol] = CoinInfo(
                    symbol=symbol,
                    base_asset=s['base_currency_id'],
                    quote_asset=s['quote_currency_id'],
                    status=s['status']
                )

        return symbols
    
    async def get_ohlcv(self, symbol: str, interval: str = "1d", limit: int = 500) -> pd.DataFrame:
        # Convert symbol format (BTCUSD -> BTC-USD)
        if len(symbol) > 3 and symbol[-3:] in ['USD', 'SDT']:
            formatted = f"{symbol[:-3]}-USD"
        else:
            formatted = symbol
        
        end_time = int(time.time())
        # Calculate start time based on interval and limit
        interval_seconds = {
            "1m": 60, "5m": 300, "15m": 900, "30m": 1800,
            "1h": 3600, "4h": 14400, "1d": 86400, "1w": 604800
        }
        start_time = end_time - (interval_seconds.get(interval, 86400) * limit)
        
        params = {
            "start": str(start_time),
            "end": str(end_time),
            "granularity": self.INTERVALS.get(interval, "ONE_DAY")
        }
        
        data = await self._request('GET', f'/api/v3/brokerage/products/{formatted}/candles', params)
        
        if not data or 'candles' not in data:
            return pd.DataFrame()
        
        rows = []
        for c in data['candles']:
            rows.append([
                int(c['start']), float(c['open']), float(c['high']),
                float(c['low']), float(c['close']), float(c['volume'])
            ])
        
        df = pd.DataFrame(rows, columns=['open_time', 'open', 'high', 'low', 'close', 'volume'])
        df['open_time'] = pd.to_datetime(df['open_time'], unit='s')
        df.set_index('open_time', inplace=True)
        df.sort_index(inplace=True)
        
        return df[['open', 'high', 'low', 'close', 'volume']]
    
    async def get_ticker_price(self, symbol: str) -> float:
        if len(symbol) > 3:
            formatted = f"{symbol[:-3]}-USD"
        else:
            formatted = symbol
        
        data = await self._request('GET', f'/api/v3/brokerage/products/{formatted}')
        return float(data.get('price', 0)) if data else 0
    
    async def place_market_order(self, symbol: str, side: str, quote_amount: float = None, base_amount: float = None) -> OrderResult:
        if len(symbol) > 3:
            formatted = f"{symbol[:-3]}-USD"
        else:
            formatted = symbol
        
        params = {
            'product_id': formatted,
            'side': side.upper(),
            'order_configuration': {
                'market_market_ioc': {}
            }
        }
        
        if quote_amount:
            params['order_configuration']['market_market_ioc']['quote_size'] = str(quote_amount)
        elif base_amount:
            params['order_configuration']['market_market_ioc']['base_size'] = str(base_amount)
        else:
            return OrderResult(success=False, error="Must specify quote_amount or base_amount")
        
        data = await self._request('POST', '/api/v3/brokerage/orders', params, signed=True)
        
        if data and 'order_id' in data:
            return OrderResult(
                success=True,
                order_id=data['order_id'],
                symbol=symbol,
                side=side,
                status=data.get('status', ''),
                raw_response=data
            )
        return OrderResult(success=False, error=str(data), raw_response=data)
    
    async def get_balances(self) -> Dict[str, float]:
        data = await self._request('GET', '/api/v3/brokerage/accounts', signed=True)
        balances = {}
        
        if data and 'accounts' in data:
            for acc in data['accounts']:
                available = float(acc.get('available_balance', {}).get('value', 0))
                if available > 0:
                    balances[acc['currency']] = available
        
        return balances


class HyperLiquidClient(BaseExchangeClient):
    """HyperLiquid exchange client"""
    
    INTERVALS = {
        "1m": "1m", "5m": "5m", "15m": "15m", "30m": "30m",
        "1h": "1h", "4h": "4h", "1d": "1d", "1w": "1w"
    }
    
    def __init__(self, api_key: str = "", api_secret: str = "", testnet: bool = False):
        super().__init__(api_key, api_secret, testnet)
        if testnet:
            self.base_url = "https://api.hyperliquid-testnet.xyz"
        else:
            self.base_url = "https://api.hyperliquid.xyz"
    
    async def _request(self, method: str, endpoint: str, params: dict = None, signed: bool = False) -> dict:
        session = await self._get_session()
        url = f"{self.base_url}{endpoint}"
        headers = {'Content-Type': 'application/json'}
        
        try:
            if method == 'GET':
                async with session.get(url, params=params, headers=headers) as resp:
                    return await resp.json()
            elif method == 'POST':
                async with session.post(url, json=params, headers=headers) as resp:
                    return await resp.json()
        except Exception as e:
            return {"error": str(e)}
    
    async def get_symbols(self, quote_asset: str = "USDT") -> Dict[str, CoinInfo]:
        # HyperLiquid uses POST for info requests
        data = await self._request('POST', '/info', {'type': 'meta'})
        symbols = {}
        
        if not data or 'universe' not in data:
            return symbols
        
        for s in data['universe']:
            symbol = s['name'] + 'USDT'
            symbols[symbol] = CoinInfo(
                symbol=symbol,
                base_asset=s['name'],
                quote_asset='USDT',
                status='TRADING'
            )
        
        return symbols
    
    async def get_ohlcv(self, symbol: str, interval: str = "1d", limit: int = 500) -> pd.DataFrame:
        # Remove USDT suffix for HyperLiquid
        coin = symbol.replace('USDT', '').replace('USD', '')
        
        end_time = int(time.time() * 1000)
        interval_ms = {
            "1m": 60000, "5m": 300000, "15m": 900000, "30m": 1800000,
            "1h": 3600000, "4h": 14400000, "1d": 86400000, "1w": 604800000
        }
        start_time = end_time - (interval_ms.get(interval, 86400000) * limit)
        
        params = {
            'type': 'candleSnapshot',
            'req': {
                'coin': coin,
                'interval': self.INTERVALS.get(interval, '1d'),
                'startTime': start_time,
                'endTime': end_time
            }
        }
        
        data = await self._request('POST', '/info', params)
        
        if not data or not isinstance(data, list):
            return pd.DataFrame()
        
        rows = []
        for c in data:
            rows.append([
                c['t'], float(c['o']), float(c['h']),
                float(c['l']), float(c['c']), float(c['v'])
            ])
        
        df = pd.DataFrame(rows, columns=['open_time', 'open', 'high', 'low', 'close', 'volume'])
        df['open_time'] = pd.to_datetime(df['open_time'], unit='ms')
        df.set_index('open_time', inplace=True)
        
        return df[['open', 'high', 'low', 'close', 'volume']]
    
    async def get_ticker_price(self, symbol: str) -> float:
        coin = symbol.replace('USDT', '').replace('USD', '')
        data = await self._request('POST', '/info', {'type': 'allMids'})
        
        if data and coin in data:
            return float(data[coin])
        return 0
    
    async def place_market_order(self, symbol: str, side: str, quote_amount: float = None, base_amount: float = None) -> OrderResult:
        # HyperLiquid requires wallet signature - simplified version
        return OrderResult(
            success=False, 
            error="HyperLiquid requires wallet-based authentication. Use their SDK for trading."
        )
    
    async def get_balances(self) -> Dict[str, float]:
        # Requires wallet address
        return {}


def get_exchange_client(exchange: Exchange, api_key: str = "", api_secret: str = "", testnet: bool = False) -> BaseExchangeClient:
    """Factory function to get exchange client"""
    if exchange == Exchange.BINANCE:
        return BinanceClient(api_key, api_secret, testnet)
    elif exchange == Exchange.MEXC:
        return MEXCClient(api_key, api_secret, testnet)
    elif exchange == Exchange.BYBIT:
        return ByBitClient(api_key, api_secret, testnet)
    elif exchange == Exchange.COINBASE:
        return CoinbaseClient(api_key, api_secret, testnet)
    elif exchange == Exchange.HYPERLIQUID:
        return HyperLiquidClient(api_key, api_secret, testnet)
    else:
        raise ValueError(f"Unsupported exchange: {exchange}")
