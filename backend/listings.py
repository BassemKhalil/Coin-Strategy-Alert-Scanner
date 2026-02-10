"""
Listings Monitor
Tracks new and upcoming coin listings across multiple exchanges

Features:
- Monitor recently listed coins
- Track announced/upcoming listings with countdown
- Aggregate listings from multiple exchanges
"""

import asyncio
import aiohttp
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, asdict
from enum import Enum
import re
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class NewListing:
    """A newly listed coin on an exchange"""
    symbol: str
    base_asset: str
    quote_asset: str
    exchange: str
    listing_date: datetime
    days_since_listing: int
    first_price: Optional[float] = None
    current_price: Optional[float] = None
    price_change_pct: Optional[float] = None
    
    def to_dict(self) -> dict:
        d = asdict(self)
        d['listing_date'] = self.listing_date.isoformat()
        return d


@dataclass
class UpcomingListing:
    """An announced but not yet listed coin"""
    symbol: str
    base_asset: str
    exchange: str
    listing_date: datetime
    announcement_url: Optional[str]
    trading_pairs: List[str]
    countdown_hours: float
    countdown_text: str
    source: str  # 'official', 'aggregator', 'manual'
    
    def to_dict(self) -> dict:
        d = asdict(self)
        d['listing_date'] = self.listing_date.isoformat()
        return d
    
    @staticmethod
    def calculate_countdown(listing_date: datetime) -> tuple:
        """Calculate countdown text and hours remaining"""
        now = datetime.utcnow()
        delta = listing_date - now
        
        if delta.total_seconds() <= 0:
            return 0, "Listed"
        
        hours = delta.total_seconds() / 3600
        
        if hours < 1:
            minutes = int(delta.total_seconds() / 60)
            return hours, f"{minutes}m"
        elif hours < 24:
            return hours, f"{int(hours)}h {int((hours % 1) * 60)}m"
        else:
            days = int(hours / 24)
            remaining_hours = int(hours % 24)
            return hours, f"{days}d {remaining_hours}h"


class ListingsMonitor:
    """
    Monitors exchanges for new and upcoming listings.
    
    Sources:
    - Exchange APIs (for recently listed)
    - Exchange announcement pages
    - Aggregator APIs (CoinGecko, etc.)
    - Manual entries from database
    """
    
    def __init__(self):
        self._session: Optional[aiohttp.ClientSession] = None
        self.new_listings_cache: Dict[str, List[NewListing]] = {}
        self.upcoming_cache: List[UpcomingListing] = []
        self.last_update: Optional[datetime] = None
    
    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session
    
    async def close(self):
        if self._session and not self._session.closed:
            await self._session.close()
    
    async def _fetch_json(self, url: str, headers: dict = None) -> Optional[dict]:
        """Fetch JSON from URL with error handling"""
        session = await self._get_session()
        try:
            async with session.get(url, headers=headers, timeout=10) as resp:
                if resp.status == 200:
                    return await resp.json()
        except Exception as e:
            logger.error(f"Error fetching {url}: {e}")
        return None
    
    # === New Listings Detection ===
    
    async def get_binance_new_listings(self, max_days: int = 30) -> List[NewListing]:
        """Get recently listed coins on Binance"""
        listings = []
        
        # Get all symbols and their info
        data = await self._fetch_json("https://api.binance.com/api/v3/exchangeInfo")
        if not data or 'symbols' not in data:
            return listings
        
        # Get 24h ticker for prices
        tickers = await self._fetch_json("https://api.binance.com/api/v3/ticker/24hr")
        ticker_map = {t['symbol']: t for t in tickers} if tickers else {}
        
        now = datetime.utcnow()
        
        for s in data['symbols']:
            if s['quoteAsset'] != 'USDT' or s['status'] != 'TRADING':
                continue
            
            symbol = s['symbol']
            
            # Check if coin has limited history (new listing indicator)
            # We'll check by looking at klines
            klines = await self._fetch_json(
                f"https://api.binance.com/api/v3/klines?symbol={symbol}&interval=1d&limit=60"
            )
            
            if klines and len(klines) <= max_days:
                first_candle_time = datetime.fromtimestamp(klines[0][0] / 1000)
                days_since = (now - first_candle_time).days
                
                ticker = ticker_map.get(symbol, {})
                current_price = float(ticker.get('lastPrice', 0))
                first_price = float(klines[0][1]) if klines else None
                
                price_change = None
                if first_price and current_price:
                    price_change = ((current_price / first_price) - 1) * 100
                
                listings.append(NewListing(
                    symbol=symbol,
                    base_asset=s['baseAsset'],
                    quote_asset=s['quoteAsset'],
                    exchange='binance',
                    listing_date=first_candle_time,
                    days_since_listing=days_since,
                    first_price=first_price,
                    current_price=current_price,
                    price_change_pct=price_change
                ))
            
            await asyncio.sleep(0.1)  # Rate limiting
        
        return sorted(listings, key=lambda x: x.listing_date, reverse=True)
    
    async def get_mexc_new_listings(self, max_days: int = 30) -> List[NewListing]:
        """Get recently listed coins on MEXC"""
        listings = []
        
        data = await self._fetch_json("https://api.mexc.com/api/v3/exchangeInfo")
        if not data or 'symbols' not in data:
            return listings
        
        now = datetime.utcnow()
        
        for s in data['symbols']:
            if s.get('quoteAsset') != 'USDT' or s.get('status') != 'ENABLED':
                continue
            
            symbol = s['symbol']
            
            klines = await self._fetch_json(
                f"https://api.mexc.com/api/v3/klines?symbol={symbol}&interval=1d&limit=60"
            )
            
            if klines and len(klines) <= max_days:
                first_candle_time = datetime.fromtimestamp(klines[0][0] / 1000)
                days_since = (now - first_candle_time).days
                
                listings.append(NewListing(
                    symbol=symbol,
                    base_asset=s['baseAsset'],
                    quote_asset=s['quoteAsset'],
                    exchange='mexc',
                    listing_date=first_candle_time,
                    days_since_listing=days_since
                ))
            
            await asyncio.sleep(0.1)
        
        return sorted(listings, key=lambda x: x.listing_date, reverse=True)
    
    async def get_bybit_new_listings(self, max_days: int = 30) -> List[NewListing]:
        """Get recently listed coins on ByBit"""
        listings = []
        
        data = await self._fetch_json(
            "https://api.bybit.com/v5/market/instruments-info?category=spot"
        )
        
        if not data or 'result' not in data or 'list' not in data['result']:
            return listings
        
        now = datetime.utcnow()
        
        for s in data['result']['list']:
            if s.get('quoteCoin') != 'USDT' or s.get('status') != 'Trading':
                continue
            
            symbol = s['symbol']
            
            klines = await self._fetch_json(
                f"https://api.bybit.com/v5/market/kline?category=spot&symbol={symbol}&interval=D&limit=60"
            )
            
            if klines and 'result' in klines and 'list' in klines['result']:
                kline_list = klines['result']['list']
                if len(kline_list) <= max_days and len(kline_list) > 0:
                    # ByBit returns newest first
                    first_candle_time = datetime.fromtimestamp(int(kline_list[-1][0]) / 1000)
                    days_since = (now - first_candle_time).days
                    
                    listings.append(NewListing(
                        symbol=symbol,
                        base_asset=s['baseCoin'],
                        quote_asset=s['quoteCoin'],
                        exchange='bybit',
                        listing_date=first_candle_time,
                        days_since_listing=days_since
                    ))
            
            await asyncio.sleep(0.1)
        
        return sorted(listings, key=lambda x: x.listing_date, reverse=True)
    
    async def get_all_new_listings(self, max_days: int = 30, exchanges: List[str] = None) -> List[NewListing]:
        """Get new listings from all specified exchanges"""
        if exchanges is None:
            exchanges = ['binance', 'mexc', 'bybit']
        
        all_listings = []
        
        tasks = []
        if 'binance' in exchanges:
            tasks.append(('binance', self.get_binance_new_listings(max_days)))
        if 'mexc' in exchanges:
            tasks.append(('mexc', self.get_mexc_new_listings(max_days)))
        if 'bybit' in exchanges:
            tasks.append(('bybit', self.get_bybit_new_listings(max_days)))
        
        results = await asyncio.gather(*[t[1] for t in tasks], return_exceptions=True)
        
        for (exchange, _), result in zip(tasks, results):
            if isinstance(result, list):
                all_listings.extend(result)
                logger.info(f"Found {len(result)} new listings on {exchange}")
            else:
                logger.error(f"Error getting listings from {exchange}: {result}")
        
        # Sort by listing date, newest first
        all_listings.sort(key=lambda x: x.listing_date, reverse=True)
        
        return all_listings
    
    # === Upcoming Listings ===
    
    async def get_binance_announcements(self) -> List[UpcomingListing]:
        """
        Fetch upcoming listings from Binance announcements.
        Note: This requires parsing their announcement page or API.
        """
        upcoming = []
        
        # Binance announcement API (unofficial, may change)
        data = await self._fetch_json(
            "https://www.binance.com/bapi/composite/v1/public/cms/article/list/query"
            "?type=1&pageNo=1&pageSize=20&catalogId=48"
        )
        
        if not data or 'data' not in data or 'catalogs' not in data['data']:
            return upcoming
        
        now = datetime.utcnow()
        
        for article in data['data'].get('articles', []):
            title = article.get('title', '')
            
            # Look for "Will List" announcements
            if 'Will List' in title or 'will list' in title.lower():
                # Try to extract coin symbol from title
                # Common format: "Binance Will List CoinName (SYMBOL)"
                match = re.search(r'\(([A-Z0-9]+)\)', title)
                if match:
                    symbol = match.group(1)
                    
                    # Try to find listing date/time in article
                    release_date = datetime.fromtimestamp(article.get('releaseDate', 0) / 1000)
                    
                    # Estimate listing time (usually 1-3 days after announcement)
                    # This is a rough estimate - real implementation would parse the article
                    estimated_listing = release_date + timedelta(days=2)
                    
                    hours, countdown_text = UpcomingListing.calculate_countdown(estimated_listing)
                    
                    if hours > 0:  # Only include if not yet listed
                        upcoming.append(UpcomingListing(
                            symbol=symbol,
                            base_asset=symbol,
                            exchange='binance',
                            listing_date=estimated_listing,
                            announcement_url=f"https://www.binance.com/en/support/announcement/{article.get('code', '')}",
                            trading_pairs=[f"{symbol}USDT"],
                            countdown_hours=hours,
                            countdown_text=countdown_text,
                            source='official'
                        ))
        
        return upcoming
    
    async def get_upcoming_from_aggregator(self) -> List[UpcomingListing]:
        """
        Fetch upcoming listings from aggregator services.
        Uses CoinMarketCal API or similar services.
        """
        upcoming = []
        
        # CoinGecko new coins (as a proxy for recent/upcoming listings)
        data = await self._fetch_json(
            "https://api.coingecko.com/api/v3/coins/list?include_platform=false"
        )
        
        # Note: CoinGecko doesn't provide listing dates directly
        # This is a placeholder for a real aggregator API
        
        return upcoming
    
    async def get_all_upcoming_listings(self, exchanges: List[str] = None) -> List[UpcomingListing]:
        """Get all upcoming listings across exchanges"""
        all_upcoming = []
        
        try:
            binance_upcoming = await self.get_binance_announcements()
            all_upcoming.extend(binance_upcoming)
        except Exception as e:
            logger.error(f"Error fetching Binance announcements: {e}")
        
        try:
            aggregator_upcoming = await self.get_upcoming_from_aggregator()
            all_upcoming.extend(aggregator_upcoming)
        except Exception as e:
            logger.error(f"Error fetching aggregator listings: {e}")
        
        # Sort by listing date, soonest first
        all_upcoming.sort(key=lambda x: x.listing_date)
        
        # Update countdown values
        for listing in all_upcoming:
            listing.countdown_hours, listing.countdown_text = \
                UpcomingListing.calculate_countdown(listing.listing_date)
        
        return all_upcoming
    
    async def refresh_all(self, exchanges: List[str] = None) -> dict:
        """Refresh all listings data"""
        new_listings = await self.get_all_new_listings(exchanges=exchanges)
        upcoming = await self.get_all_upcoming_listings(exchanges=exchanges)
        
        self.new_listings_cache = {}
        for listing in new_listings:
            if listing.exchange not in self.new_listings_cache:
                self.new_listings_cache[listing.exchange] = []
            self.new_listings_cache[listing.exchange].append(listing)
        
        self.upcoming_cache = upcoming
        self.last_update = datetime.utcnow()
        
        return {
            'new_listings': len(new_listings),
            'upcoming': len(upcoming),
            'last_update': self.last_update.isoformat()
        }
