"""
Multi-Exchange Client
Supports Binance and MEXC with unified interface
"""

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


class Exchange(Enum):
    BINANCE = "binance"
    MEXC = "mexc"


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
            self._session = aiohttp.ClientSession()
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
            if s.get('quoteAsset') == quote_asset and s.get('status') == 'ENABLED':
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


def get_exchange_client(exchange: Exchange, api_key: str = "", api_secret: str = "", testnet: bool = False) -> BaseExchangeClient:
    """Factory function to get exchange client"""
    if exchange == Exchange.BINANCE:
        return BinanceClient(api_key, api_secret, testnet)
    elif exchange == Exchange.MEXC:
        return MEXCClient(api_key, api_secret, testnet)
    else:
        raise ValueError(f"Unsupported exchange: {exchange}")
