"""
Listings Monitor
Tracks new and upcoming coin listings across multiple exchanges.

Optimized to cache results and use batch-efficient detection:
- Instead of checking every symbol's klines, gets all symbols then batch-checks
  only those not seen before or recently added
- Results are cached for 30 minutes to avoid repeated slow API calls
"""

import asyncio
import aiohttp
import re
from datetime import datetime, timedelta
from typing import Optional, List, Dict
from dataclasses import dataclass, asdict
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

CACHE_TTL_MINUTES = 30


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
    source: str

    def to_dict(self) -> dict:
        d = asdict(self)
        d['listing_date'] = self.listing_date.isoformat()
        return d

    @staticmethod
    def calculate_countdown(listing_date: datetime) -> tuple:
        now = datetime.utcnow()
        delta = listing_date - now
        if delta.total_seconds() <= 0:
            return 0, "Listed"
        hours = delta.total_seconds() / 3600
        if hours < 1:
            return hours, f"{int(delta.total_seconds() / 60)}m"
        elif hours < 24:
            return hours, f"{int(hours)}h {int((hours % 1) * 60)}m"
        else:
            return hours, f"{int(hours / 24)}d {int(hours % 24)}h"


class ListingsMonitor:
    """
    Monitors exchanges for new and upcoming listings with caching.
    """

    def __init__(self):
        self._session: Optional[aiohttp.ClientSession] = None
        self._new_listings_cache: List[NewListing] = []
        self._upcoming_cache: List[UpcomingListing] = []
        self._cache_time: Optional[datetime] = None

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            timeout = aiohttp.ClientTimeout(total=15)
            self._session = aiohttp.ClientSession(timeout=timeout)
        return self._session

    async def close(self):
        if self._session and not self._session.closed:
            await self._session.close()

    async def _fetch_json(self, url: str) -> Optional[dict]:
        session = await self._get_session()
        try:
            async with session.get(url) as resp:
                if resp.status == 200:
                    return await resp.json()
        except Exception as e:
            logger.error(f"Listings fetch error ({url[:80]}): {e}")
        return None

    def _cache_valid(self) -> bool:
        if self._cache_time is None:
            return False
        return (datetime.utcnow() - self._cache_time).total_seconds() < CACHE_TTL_MINUTES * 60

    # === New Listings Detection ===

    async def _check_symbol_age(self, exchange: str, symbol: str, base_url: str, max_days: int) -> Optional[NewListing]:
        """Check if a symbol was listed within max_days by requesting limited klines."""
        now = datetime.utcnow()
        start_time = int((now - timedelta(days=max_days + 5)).timestamp() * 1000)

        if exchange == 'binance':
            url = f"{base_url}/api/v3/klines?symbol={symbol}&interval=1d&startTime={start_time}&limit=60"
        elif exchange == 'mexc':
            url = f"{base_url}/api/v3/klines?symbol={symbol}&interval=1d&startTime={start_time}&limit=60"
        elif exchange == 'bybit':
            url = f"https://api.bybit.com/v5/market/kline?category=spot&symbol={symbol}&interval=D&start={start_time}&limit=60"
        else:
            return None

        data = await self._fetch_json(url)
        if not data:
            return None

        # Parse klines
        if exchange == 'bybit':
            klines = data.get('result', {}).get('list', [])
            if not klines or len(klines) > max_days:
                return None
            # ByBit returns newest first
            first_ts = int(klines[-1][0]) / 1000
            first_price = float(klines[-1][1])
            current_price = float(klines[0][4])
        else:
            klines = data if isinstance(data, list) else []
            if not klines or len(klines) > max_days:
                return None
            first_ts = klines[0][0] / 1000
            first_price = float(klines[0][1])
            current_price = float(klines[-1][4])

        listing_date = datetime.fromtimestamp(first_ts)
        days_since = (now - listing_date).days
        price_change = ((current_price / first_price) - 1) * 100 if first_price > 0 else None

        base_asset = symbol.replace('USDT', '')
        return NewListing(
            symbol=symbol, base_asset=base_asset, quote_asset='USDT',
            exchange=exchange, listing_date=listing_date,
            days_since_listing=days_since, first_price=first_price,
            current_price=current_price, price_change_pct=price_change,
        )

    async def _get_exchange_new_listings(self, exchange: str, max_days: int) -> List[NewListing]:
        """Get new listings for a specific exchange using batch checking."""
        listings = []

        if exchange == 'binance':
            base_url = "https://api.binance.com"
            info = await self._fetch_json(f"{base_url}/api/v3/exchangeInfo")
            if not info or 'symbols' not in info:
                return listings
            symbols = [
                s['symbol'] for s in info['symbols']
                if s.get('quoteAsset') == 'USDT' and s.get('status') == 'TRADING'
            ]
        elif exchange == 'mexc':
            base_url = "https://api.mexc.com"
            info = await self._fetch_json(f"{base_url}/api/v3/exchangeInfo")
            if not info or 'symbols' not in info:
                return listings
            symbols = [
                s['symbol'] for s in info['symbols']
                if s.get('quoteAsset') == 'USDT' and s.get('status') in ('ENABLED', '1', 'TRADING')
            ]
        elif exchange == 'bybit':
            info = await self._fetch_json(
                "https://api.bybit.com/v5/market/instruments-info?category=spot"
            )
            if not info or 'result' not in info:
                return listings
            symbols = [
                s['symbol'] for s in info['result'].get('list', [])
                if s.get('quoteCoin') == 'USDT' and s.get('status') == 'Trading'
            ]
            base_url = "https://api.bybit.com"
        else:
            return listings

        logger.info(f"Checking {len(symbols)} {exchange} symbols for new listings...")

        # Only check the last ~200 symbols (exchanges typically append new ones at the end)
        # This dramatically reduces API calls
        candidates = symbols[-200:] if len(symbols) > 200 else symbols

        batch_size = 10
        for i in range(0, len(candidates), batch_size):
            batch = candidates[i:i + batch_size]
            tasks = [self._check_symbol_age(exchange, sym, base_url, max_days) for sym in batch]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            for result in results:
                if isinstance(result, NewListing):
                    listings.append(result)

            await asyncio.sleep(0.3)

        logger.info(f"Found {len(listings)} new listings on {exchange}")
        return sorted(listings, key=lambda x: x.listing_date, reverse=True)

    async def get_all_new_listings(self, max_days: int = 30, exchanges: List[str] = None) -> List[NewListing]:
        """Get new listings from all exchanges, using cache if fresh."""
        if self._cache_valid() and self._new_listings_cache:
            return self._new_listings_cache

        if exchanges is None:
            exchanges = ['binance', 'mexc', 'bybit']

        tasks = [self._get_exchange_new_listings(ex, max_days) for ex in exchanges]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        all_listings = []
        for ex, result in zip(exchanges, results):
            if isinstance(result, list):
                all_listings.extend(result)
            else:
                logger.error(f"Listings error for {ex}: {result}")

        all_listings.sort(key=lambda x: x.listing_date, reverse=True)
        self._new_listings_cache = all_listings
        self._cache_time = datetime.utcnow()
        return all_listings

    # === Upcoming Listings ===

    async def get_binance_announcements(self) -> List[UpcomingListing]:
        """
        Fetch upcoming listings from Binance announcements.
        Uses the Binance CMS API to find "Will List" announcements.
        """
        upcoming = []
        data = await self._fetch_json(
            "https://www.binance.com/bapi/composite/v1/public/cms/article/list/query"
            "?type=1&pageNo=1&pageSize=20&catalogId=48"
        )

        if not data or 'data' not in data:
            return upcoming

        articles = data['data'].get('articles', [])
        if not articles:
            catalogs = data['data'].get('catalogs', [])
            for catalog in catalogs:
                articles.extend(catalog.get('articles', []))

        for article in articles:
            title = article.get('title', '')

            if 'will list' in title.lower():
                matches = re.findall(r'\(([A-Z0-9]+)\)', title)
                release_date = datetime.fromtimestamp(article.get('releaseDate', 0) / 1000)

                for symbol in matches:
                    if symbol in ('UTC', 'API', 'USD', 'USDT', 'BTC', 'ETH', 'BNB'):
                        continue

                    date_match = re.search(
                        r'(\d{4}-\d{2}-\d{2})\s+(\d{1,2}:\d{2})\s*\(?\s*UTC',
                        title
                    )
                    if date_match:
                        try:
                            estimated_listing = datetime.strptime(
                                f"{date_match.group(1)} {date_match.group(2)}",
                                "%Y-%m-%d %H:%M"
                            )
                        except ValueError:
                            estimated_listing = release_date + timedelta(days=1)
                    else:
                        estimated_listing = release_date + timedelta(days=1)

                    hours, text = UpcomingListing.calculate_countdown(estimated_listing)

                    if hours > 0:
                        upcoming.append(UpcomingListing(
                            symbol=symbol, base_asset=symbol, exchange='binance',
                            listing_date=estimated_listing,
                            announcement_url=f"https://www.binance.com/en/support/announcement/{article.get('code', '')}",
                            trading_pairs=[f"{symbol}USDT"],
                            countdown_hours=hours, countdown_text=text, source='official',
                        ))

        return upcoming

    async def get_mexc_announcements(self) -> List[UpcomingListing]:
        """Fetch upcoming listings from MEXC announcements."""
        upcoming = []

        data = await self._fetch_json(
            "https://www.mexc.com/api/platform/cms/article"
            "?pageNum=1&pageSize=20&category=listing"
        )

        if not data or 'data' not in data:
            return upcoming

        articles = data['data'].get('list', data['data'].get('articles', []))
        if isinstance(data['data'], list):
            articles = data['data']

        for article in articles:
            title = article.get('title', '') or article.get('name', '')

            if 'listing' in title.lower() or 'will list' in title.lower():
                matches = re.findall(r'\(([A-Z0-9]+)\)', title)

                create_time = article.get('createTime', article.get('releaseDate', 0))
                if isinstance(create_time, str):
                    try:
                        release_date = datetime.fromisoformat(create_time.replace('Z', '+00:00')).replace(tzinfo=None)
                    except ValueError:
                        release_date = datetime.utcnow()
                elif create_time > 0:
                    release_date = datetime.fromtimestamp(create_time / 1000)
                else:
                    release_date = datetime.utcnow()

                for symbol in matches:
                    if symbol in ('UTC', 'API', 'USD', 'USDT', 'MEX', 'MX'):
                        continue

                    date_match = re.search(
                        r'(\d{4}-\d{2}-\d{2})\s+(\d{1,2}:\d{2})\s*\(?\s*UTC',
                        title
                    )
                    if date_match:
                        try:
                            estimated_listing = datetime.strptime(
                                f"{date_match.group(1)} {date_match.group(2)}",
                                "%Y-%m-%d %H:%M"
                            )
                        except ValueError:
                            estimated_listing = release_date + timedelta(hours=12)
                    else:
                        estimated_listing = release_date + timedelta(hours=12)

                    hours, countdown_text = UpcomingListing.calculate_countdown(estimated_listing)

                    if hours > 0:
                        upcoming.append(UpcomingListing(
                            symbol=symbol, base_asset=symbol, exchange='mexc',
                            listing_date=estimated_listing,
                            announcement_url=article.get('url', ''),
                            trading_pairs=[f"{symbol}USDT"],
                            countdown_hours=hours, countdown_text=countdown_text,
                            source='official'
                        ))

        return upcoming

    async def get_bybit_announcements(self) -> List[UpcomingListing]:
        """Fetch upcoming listings from ByBit announcements."""
        upcoming = []

        data = await self._fetch_json(
            "https://api.bybit.com/v5/announcements/index"
            "?locale=en-US&type=new_crypto&limit=20"
        )

        if not data or 'result' not in data:
            return upcoming

        articles = data['result'].get('list', [])

        for article in articles:
            title = article.get('title', '')

            if 'list' in title.lower() or 'launch' in title.lower():
                matches = re.findall(r'\(([A-Z0-9]+)\)', title)

                create_time = article.get('publishTime', article.get('dateTimestamp', 0))
                if isinstance(create_time, str):
                    try:
                        release_date = datetime.fromisoformat(create_time.replace('Z', '+00:00')).replace(tzinfo=None)
                    except ValueError:
                        release_date = datetime.utcnow()
                elif create_time > 0:
                    release_date = datetime.fromtimestamp(create_time / 1000)
                else:
                    release_date = datetime.utcnow()

                for symbol in matches:
                    if symbol in ('UTC', 'API', 'USD', 'USDT', 'BTC', 'ETH'):
                        continue

                    date_match = re.search(
                        r'(\d{4}-\d{2}-\d{2})\s+(\d{1,2}:\d{2})\s*\(?\s*UTC',
                        title
                    )
                    if date_match:
                        try:
                            estimated_listing = datetime.strptime(
                                f"{date_match.group(1)} {date_match.group(2)}",
                                "%Y-%m-%d %H:%M"
                            )
                        except ValueError:
                            estimated_listing = release_date + timedelta(days=1)
                    else:
                        estimated_listing = release_date + timedelta(days=1)

                    hours, countdown_text = UpcomingListing.calculate_countdown(estimated_listing)

                    if hours > 0:
                        upcoming.append(UpcomingListing(
                            symbol=symbol, base_asset=symbol, exchange='bybit',
                            listing_date=estimated_listing,
                            announcement_url=article.get('url', ''),
                            trading_pairs=[f"{symbol}USDT"],
                            countdown_hours=hours, countdown_text=countdown_text,
                            source='official'
                        ))

        return upcoming

    async def get_all_upcoming_listings(self, exchanges: List[str] = None) -> List[UpcomingListing]:
        """Get all upcoming listings across exchanges"""
        if exchanges is None:
            exchanges = ['binance', 'mexc', 'bybit']

        all_upcoming = []

        tasks = []
        if 'binance' in exchanges:
            tasks.append(('binance', self.get_binance_announcements()))
        if 'mexc' in exchanges:
            tasks.append(('mexc', self.get_mexc_announcements()))
        if 'bybit' in exchanges:
            tasks.append(('bybit', self.get_bybit_announcements()))

        results = await asyncio.gather(*[t[1] for t in tasks], return_exceptions=True)

        for (exchange, _), result in zip(tasks, results):
            if isinstance(result, list):
                all_upcoming.extend(result)
                logger.info(f"Found {len(result)} upcoming listings from {exchange}")
            else:
                logger.error(f"Error fetching upcoming from {exchange}: {result}")

        seen = set()
        deduped = []
        for listing in all_upcoming:
            key = f"{listing.symbol}-{listing.exchange}"
            if key not in seen:
                seen.add(key)
                deduped.append(listing)
        all_upcoming = deduped

        all_upcoming.sort(key=lambda x: x.listing_date)

        for listing in all_upcoming:
            listing.countdown_hours, listing.countdown_text = \
                UpcomingListing.calculate_countdown(listing.listing_date)

        return all_upcoming

    async def refresh_all(self, exchanges: List[str] = None) -> dict:
        self._cache_time = None  # Force refresh
        new_listings = await self.get_all_new_listings(exchanges=exchanges)
        upcoming = await self.get_all_upcoming_listings(exchanges=exchanges)
        self._upcoming_cache = upcoming
        return {
            'new_listings': len(new_listings),
            'upcoming': len(upcoming),
            'last_update': datetime.utcnow().isoformat(),
        }
