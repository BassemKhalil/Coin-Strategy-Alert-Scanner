"""
Database Models and Operations
SQLite-based storage for trades, positions, signals, and settings.
"""

import sqlite3
import json
from datetime import datetime
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, asdict
from contextlib import contextmanager
from pathlib import Path

from encryption import encrypt_value, decrypt_value, migrate_plaintext_key

DB_PATH = Path(__file__).parent / "portfolio_tools.db"


@dataclass
class Trade:
    id: Optional[int]
    symbol: str
    exchange: str
    side: str  # 'BUY' or 'SELL'
    quantity: float
    price: float
    quote_amount: float
    order_id: str
    timeframe: str
    signal_type: str  # 'ENTRY', 'EXIT', 'MANUAL'
    timestamp: datetime
    notes: str = ""

    def to_dict(self) -> dict:
        d = asdict(self)
        d['timestamp'] = self.timestamp.isoformat()
        return d


@dataclass
class Position:
    id: Optional[int]
    symbol: str
    exchange: str
    timeframe: str
    quantity: float
    entry_price: float
    entry_time: datetime
    current_price: float = 0.0
    unrealized_pnl: float = 0.0
    unrealized_pnl_pct: float = 0.0
    status: str = "OPEN"
    exit_price: float = 0.0
    exit_time: Optional[datetime] = None
    realized_pnl: float = 0.0
    realized_pnl_pct: float = 0.0

    def to_dict(self) -> dict:
        d = asdict(self)
        d['entry_time'] = self.entry_time.isoformat()
        d['exit_time'] = self.exit_time.isoformat() if self.exit_time else None
        return d

    def update_unrealized(self, current_price: float):
        self.current_price = current_price
        self.unrealized_pnl = (current_price - self.entry_price) * self.quantity
        self.unrealized_pnl_pct = ((current_price / self.entry_price) - 1) * 100 if self.entry_price > 0 else 0


@dataclass
class Signal:
    id: Optional[int]
    symbol: str
    exchange: str
    timeframe: str
    signal_type: str  # 'LONG_ENTRY', 'LONG_EXIT'
    price: float
    hband: float
    lband: float
    filter_value: float
    is_first_trigger: bool
    timestamp: datetime
    executed: bool = False
    signal_category: str = "ALL"
    strategy_name: str = "gaussian_channel"
    indicator_data: str = ""

    def to_dict(self) -> dict:
        d = asdict(self)
        d['timestamp'] = self.timestamp.isoformat()
        if self.indicator_data:
            try:
                d['indicator_values'] = json.loads(self.indicator_data)
            except (json.JSONDecodeError, TypeError):
                d['indicator_values'] = {}
        else:
            d['indicator_values'] = {}
        return d


@dataclass
class UpcomingListing:
    id: Optional[int]
    symbol: str
    base_asset: str
    exchange: str
    listing_date: datetime
    announcement_url: Optional[str]
    trading_pairs: str
    source: str
    notes: str
    notified: bool
    created_at: datetime
    countdown_hours: float = 0
    countdown_text: str = ""

    def to_dict(self) -> dict:
        d = asdict(self)
        d['listing_date'] = self.listing_date.isoformat()
        d['created_at'] = self.created_at.isoformat()
        now = datetime.utcnow()
        delta = self.listing_date - now
        if delta.total_seconds() > 0:
            hours = delta.total_seconds() / 3600
            d['countdown_hours'] = hours
            if hours < 1:
                d['countdown_text'] = f"{int(delta.total_seconds() / 60)}m"
            elif hours < 24:
                d['countdown_text'] = f"{int(hours)}h {int((hours % 1) * 60)}m"
            else:
                days = int(hours / 24)
                d['countdown_text'] = f"{days}d {int(hours % 24)}h"
        else:
            d['countdown_hours'] = 0
            d['countdown_text'] = "Listed"
        return d


@dataclass
class ExchangeSettings:
    id: Optional[int]
    exchange: str
    api_key: str
    api_secret: str
    testnet: bool
    enabled: bool
    position_size_usdt: float
    auto_trade: bool

    def to_dict(self) -> dict:
        d = asdict(self)
        d['api_key'] = ('***' + d['api_key'][-4:]) if d['api_key'] and len(d['api_key']) > 4 else '***'
        d['api_secret'] = '***' + d['api_secret'][-4:] if d['api_secret'] and len(d['api_secret']) > 4 else '***'
        return d


class Database:
    """Database manager for Portfolio Tools."""

    def __init__(self, db_path: str = None):
        self.db_path = db_path or str(DB_PATH)
        self._init_db()

    @contextmanager
    def _get_conn(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_db(self):
        with self._get_conn() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS trades (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    exchange TEXT NOT NULL,
                    side TEXT NOT NULL,
                    quantity REAL NOT NULL,
                    price REAL NOT NULL,
                    quote_amount REAL NOT NULL,
                    order_id TEXT,
                    timeframe TEXT,
                    signal_type TEXT,
                    timestamp TEXT NOT NULL,
                    notes TEXT
                );

                CREATE TABLE IF NOT EXISTS positions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    exchange TEXT NOT NULL,
                    timeframe TEXT NOT NULL,
                    quantity REAL NOT NULL,
                    entry_price REAL NOT NULL,
                    entry_time TEXT NOT NULL,
                    current_price REAL DEFAULT 0,
                    unrealized_pnl REAL DEFAULT 0,
                    unrealized_pnl_pct REAL DEFAULT 0,
                    status TEXT DEFAULT 'OPEN',
                    exit_price REAL DEFAULT 0,
                    exit_time TEXT,
                    realized_pnl REAL DEFAULT 0,
                    realized_pnl_pct REAL DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS signals (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    exchange TEXT NOT NULL,
                    timeframe TEXT NOT NULL,
                    signal_type TEXT NOT NULL,
                    signal_category TEXT DEFAULT 'ALL',
                    price REAL NOT NULL,
                    hband REAL NOT NULL,
                    lband REAL NOT NULL,
                    filter_value REAL NOT NULL,
                    is_first_trigger INTEGER DEFAULT 0,
                    timestamp TEXT NOT NULL,
                    executed INTEGER DEFAULT 0,
                    strategy_name TEXT DEFAULT 'gaussian_channel',
                    indicator_data TEXT DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS exchange_settings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    exchange TEXT UNIQUE NOT NULL,
                    api_key TEXT,
                    api_secret TEXT,
                    testnet INTEGER DEFAULT 1,
                    enabled INTEGER DEFAULT 0,
                    position_size_usdt REAL DEFAULT 100,
                    auto_trade INTEGER DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS upcoming_listings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    base_asset TEXT NOT NULL,
                    exchange TEXT NOT NULL,
                    listing_date TEXT NOT NULL,
                    announcement_url TEXT,
                    trading_pairs TEXT,
                    source TEXT DEFAULT 'manual',
                    notes TEXT,
                    notified INTEGER DEFAULT 0,
                    created_at TEXT NOT NULL,
                    UNIQUE(symbol, exchange, listing_date)
                );

                CREATE TABLE IF NOT EXISTS app_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT
                );

                CREATE INDEX IF NOT EXISTS idx_trades_symbol ON trades(symbol);
                CREATE INDEX IF NOT EXISTS idx_positions_symbol ON positions(symbol);
                CREATE INDEX IF NOT EXISTS idx_positions_status ON positions(status);
                CREATE INDEX IF NOT EXISTS idx_signals_symbol ON signals(symbol);
                CREATE INDEX IF NOT EXISTS idx_signals_timestamp ON signals(timestamp);
                CREATE INDEX IF NOT EXISTS idx_signals_category ON signals(signal_category);
                CREATE INDEX IF NOT EXISTS idx_signals_strategy ON signals(strategy_name);
                CREATE INDEX IF NOT EXISTS idx_upcoming_exchange ON upcoming_listings(exchange);
                CREATE INDEX IF NOT EXISTS idx_upcoming_date ON upcoming_listings(listing_date);
            """)

            # Migrate: add new columns to existing DBs
            self._safe_add_column(conn, "signals", "strategy_name", "TEXT DEFAULT 'gaussian_channel'")
            self._safe_add_column(conn, "signals", "indicator_data", "TEXT DEFAULT ''")

    @staticmethod
    def _safe_add_column(conn, table: str, column: str, definition: str):
        try:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
        except sqlite3.OperationalError:
            pass  # Column already exists

    # === Trade Operations ===

    def add_trade(self, trade: Trade) -> int:
        with self._get_conn() as conn:
            cursor = conn.execute("""
                INSERT INTO trades (symbol, exchange, side, quantity, price, quote_amount,
                                   order_id, timeframe, signal_type, timestamp, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (trade.symbol, trade.exchange, trade.side, trade.quantity, trade.price,
                  trade.quote_amount, trade.order_id, trade.timeframe, trade.signal_type,
                  trade.timestamp.isoformat(), trade.notes))
            return cursor.lastrowid

    def get_trades(self, symbol: str = None, limit: int = 100) -> List[Trade]:
        with self._get_conn() as conn:
            if symbol:
                rows = conn.execute(
                    "SELECT * FROM trades WHERE symbol = ? ORDER BY timestamp DESC LIMIT ?",
                    (symbol, limit)
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM trades ORDER BY timestamp DESC LIMIT ?",
                    (limit,)
                ).fetchall()
            return [Trade(
                id=r['id'], symbol=r['symbol'], exchange=r['exchange'],
                side=r['side'], quantity=r['quantity'], price=r['price'],
                quote_amount=r['quote_amount'], order_id=r['order_id'],
                timeframe=r['timeframe'], signal_type=r['signal_type'],
                timestamp=datetime.fromisoformat(r['timestamp']),
                notes=r['notes'] or ""
            ) for r in rows]

    # === Position Operations ===

    def add_position(self, position: Position) -> int:
        with self._get_conn() as conn:
            cursor = conn.execute("""
                INSERT INTO positions (symbol, exchange, timeframe, quantity, entry_price,
                                      entry_time, status)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (position.symbol, position.exchange, position.timeframe, position.quantity,
                  position.entry_price, position.entry_time.isoformat(), position.status))
            return cursor.lastrowid

    def get_open_positions(self) -> List[Position]:
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM positions WHERE status = 'OPEN' ORDER BY entry_time DESC"
            ).fetchall()
            return [self._row_to_position(r) for r in rows]

    def get_all_positions(self, limit: int = 100) -> List[Position]:
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM positions ORDER BY entry_time DESC LIMIT ?",
                (limit,)
            ).fetchall()
            return [self._row_to_position(r) for r in rows]

    def _row_to_position(self, r) -> Position:
        return Position(
            id=r['id'], symbol=r['symbol'], exchange=r['exchange'],
            timeframe=r['timeframe'], quantity=r['quantity'],
            entry_price=r['entry_price'],
            entry_time=datetime.fromisoformat(r['entry_time']),
            current_price=r['current_price'], unrealized_pnl=r['unrealized_pnl'],
            unrealized_pnl_pct=r['unrealized_pnl_pct'], status=r['status'],
            exit_price=r['exit_price'],
            exit_time=datetime.fromisoformat(r['exit_time']) if r['exit_time'] else None,
            realized_pnl=r['realized_pnl'], realized_pnl_pct=r['realized_pnl_pct']
        )

    def update_position_price(self, position_id: int, current_price: float,
                              unrealized_pnl: float, unrealized_pnl_pct: float):
        with self._get_conn() as conn:
            conn.execute("""
                UPDATE positions SET current_price = ?, unrealized_pnl = ?, unrealized_pnl_pct = ?
                WHERE id = ?
            """, (current_price, unrealized_pnl, unrealized_pnl_pct, position_id))

    def close_position(self, position_id: int, exit_price: float, exit_time: datetime,
                       realized_pnl: float, realized_pnl_pct: float):
        with self._get_conn() as conn:
            conn.execute("""
                UPDATE positions SET status = 'CLOSED', exit_price = ?, exit_time = ?,
                realized_pnl = ?, realized_pnl_pct = ?, current_price = ?,
                unrealized_pnl = 0, unrealized_pnl_pct = 0
                WHERE id = ?
            """, (exit_price, exit_time.isoformat(), realized_pnl, realized_pnl_pct,
                  exit_price, position_id))

    def get_position_by_symbol(self, symbol: str, exchange: str, timeframe: str) -> Optional[Position]:
        with self._get_conn() as conn:
            row = conn.execute("""
                SELECT * FROM positions
                WHERE symbol = ? AND exchange = ? AND timeframe = ? AND status = 'OPEN'
            """, (symbol, exchange, timeframe)).fetchone()
            return self._row_to_position(row) if row else None

    # === Signal Operations ===

    def add_signal(self, signal: Signal) -> int:
        with self._get_conn() as conn:
            cursor = conn.execute("""
                INSERT INTO signals (symbol, exchange, timeframe, signal_type, signal_category,
                                    price, hband, lband, filter_value, is_first_trigger, timestamp,
                                    executed, strategy_name, indicator_data)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (signal.symbol, signal.exchange, signal.timeframe, signal.signal_type,
                  signal.signal_category, signal.price, signal.hband, signal.lband, signal.filter_value,
                  1 if signal.is_first_trigger else 0, signal.timestamp.isoformat(),
                  1 if signal.executed else 0, signal.strategy_name, signal.indicator_data))
            return cursor.lastrowid

    def get_signals(self, limit: int = 100, signal_type: str = None, category: str = None) -> List[Signal]:
        with self._get_conn() as conn:
            query = "SELECT * FROM signals WHERE 1=1"
            params = []

            if signal_type:
                query += " AND signal_type = ?"
                params.append(signal_type)
            if category:
                query += " AND signal_category = ?"
                params.append(category)

            query += " ORDER BY timestamp DESC LIMIT ?"
            params.append(limit)

            rows = conn.execute(query, params).fetchall()

            return [Signal(
                id=r['id'], symbol=r['symbol'], exchange=r['exchange'],
                timeframe=r['timeframe'], signal_type=r['signal_type'],
                signal_category=r['signal_category'] if 'signal_category' in r.keys() else 'ALL',
                price=r['price'], hband=r['hband'], lband=r['lband'],
                filter_value=r['filter_value'], is_first_trigger=bool(r['is_first_trigger']),
                timestamp=datetime.fromisoformat(r['timestamp']),
                executed=bool(r['executed']),
                strategy_name=r['strategy_name'] if 'strategy_name' in r.keys() else 'gaussian_channel',
                indicator_data=r['indicator_data'] if 'indicator_data' in r.keys() else '',
            ) for r in rows]

    def mark_signal_executed(self, signal_id: int):
        with self._get_conn() as conn:
            conn.execute("UPDATE signals SET executed = 1 WHERE id = ?", (signal_id,))

    def delete_signal(self, signal_id: int):
        with self._get_conn() as conn:
            conn.execute("DELETE FROM signals WHERE id = ?", (signal_id,))

    def delete_signals(self, signal_ids: List[int]):
        with self._get_conn() as conn:
            placeholders = ','.join('?' * len(signal_ids))
            conn.execute(f"DELETE FROM signals WHERE id IN ({placeholders})", signal_ids)

    def clear_all_signals(self) -> int:
        with self._get_conn() as conn:
            cursor = conn.execute("DELETE FROM signals")
            return cursor.rowcount

    def has_signal_for_candle(self, symbol: str, timeframe: str, candle_time: datetime) -> bool:
        with self._get_conn() as conn:
            row = conn.execute("""
                SELECT COUNT(*) as cnt FROM signals
                WHERE symbol = ? AND timeframe = ? AND timestamp >= ?
            """, (symbol, timeframe, candle_time.isoformat())).fetchone()
            return row['cnt'] > 0

    # === Exchange Settings (with encryption) ===

    def save_exchange_settings(self, settings: ExchangeSettings):
        encrypted_key = migrate_plaintext_key(settings.api_key)
        encrypted_secret = migrate_plaintext_key(settings.api_secret)
        with self._get_conn() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO exchange_settings
                (exchange, api_key, api_secret, testnet, enabled, position_size_usdt, auto_trade)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (settings.exchange, encrypted_key, encrypted_secret,
                  1 if settings.testnet else 0, 1 if settings.enabled else 0,
                  settings.position_size_usdt, 1 if settings.auto_trade else 0))

    def get_exchange_settings(self, exchange: str) -> Optional[ExchangeSettings]:
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM exchange_settings WHERE exchange = ?",
                (exchange,)
            ).fetchone()
            if row:
                return ExchangeSettings(
                    id=row['id'], exchange=row['exchange'],
                    api_key=decrypt_value(row['api_key'] or ""),
                    api_secret=decrypt_value(row['api_secret'] or ""),
                    testnet=bool(row['testnet']), enabled=bool(row['enabled']),
                    position_size_usdt=row['position_size_usdt'],
                    auto_trade=bool(row['auto_trade'])
                )
            return None

    def get_all_exchange_settings(self) -> List[ExchangeSettings]:
        with self._get_conn() as conn:
            rows = conn.execute("SELECT * FROM exchange_settings").fetchall()
            return [ExchangeSettings(
                id=r['id'], exchange=r['exchange'],
                api_key=decrypt_value(r['api_key'] or ""),
                api_secret=decrypt_value(r['api_secret'] or ""),
                testnet=bool(r['testnet']), enabled=bool(r['enabled']),
                position_size_usdt=r['position_size_usdt'],
                auto_trade=bool(r['auto_trade'])
            ) for r in rows]

    # === PnL Calculations ===

    def get_total_pnl(self) -> Dict[str, float]:
        with self._get_conn() as conn:
            realized = conn.execute(
                "SELECT COALESCE(SUM(realized_pnl), 0) as total FROM positions WHERE status = 'CLOSED'"
            ).fetchone()['total']
            unrealized = conn.execute(
                "SELECT COALESCE(SUM(unrealized_pnl), 0) as total FROM positions WHERE status = 'OPEN'"
            ).fetchone()['total']
            return {
                'realized_pnl': realized,
                'unrealized_pnl': unrealized,
                'total_pnl': realized + unrealized
            }

    def get_pnl_by_symbol(self) -> List[Dict]:
        with self._get_conn() as conn:
            rows = conn.execute("""
                SELECT symbol, exchange, timeframe,
                       SUM(CASE WHEN status = 'CLOSED' THEN realized_pnl ELSE 0 END) as realized_pnl,
                       SUM(CASE WHEN status = 'OPEN' THEN unrealized_pnl ELSE 0 END) as unrealized_pnl,
                       COUNT(*) as total_trades,
                       SUM(CASE WHEN status = 'CLOSED' AND realized_pnl > 0 THEN 1 ELSE 0 END) as winning_trades,
                       SUM(CASE WHEN status = 'CLOSED' AND realized_pnl < 0 THEN 1 ELSE 0 END) as losing_trades
                FROM positions
                GROUP BY symbol, exchange, timeframe
                ORDER BY (SUM(CASE WHEN status = 'CLOSED' THEN realized_pnl ELSE 0 END) +
                         SUM(CASE WHEN status = 'OPEN' THEN unrealized_pnl ELSE 0 END)) DESC
            """).fetchall()
            return [dict(r) for r in rows]

    # === App Settings ===

    def set_setting(self, key: str, value: Any):
        with self._get_conn() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO app_settings (key, value) VALUES (?, ?)",
                (key, json.dumps(value))
            )

    def get_setting(self, key: str, default: Any = None) -> Any:
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT value FROM app_settings WHERE key = ?", (key,)
            ).fetchone()
            if row:
                return json.loads(row['value'])
            return default

    # === Upcoming Listings Operations ===

    def add_upcoming_listing(self, listing: UpcomingListing) -> int:
        with self._get_conn() as conn:
            cursor = conn.execute("""
                INSERT OR REPLACE INTO upcoming_listings
                (symbol, base_asset, exchange, listing_date, announcement_url,
                 trading_pairs, source, notes, notified, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (listing.symbol, listing.base_asset, listing.exchange,
                  listing.listing_date.isoformat(), listing.announcement_url,
                  listing.trading_pairs, listing.source, listing.notes,
                  1 if listing.notified else 0, listing.created_at.isoformat()))
            return cursor.lastrowid

    def get_upcoming_listings(self, exchange: str = None, include_past: bool = False) -> List[UpcomingListing]:
        with self._get_conn() as conn:
            query = "SELECT * FROM upcoming_listings WHERE 1=1"
            params = []
            if exchange:
                query += " AND exchange = ?"
                params.append(exchange)
            if not include_past:
                query += " AND listing_date > datetime('now')"
            query += " ORDER BY listing_date ASC"
            rows = conn.execute(query, params).fetchall()
            return [UpcomingListing(
                id=r['id'], symbol=r['symbol'], base_asset=r['base_asset'],
                exchange=r['exchange'],
                listing_date=datetime.fromisoformat(r['listing_date']),
                announcement_url=r['announcement_url'],
                trading_pairs=r['trading_pairs'] or '', source=r['source'],
                notes=r['notes'] or '', notified=bool(r['notified']),
                created_at=datetime.fromisoformat(r['created_at'])
            ) for r in rows]

    def delete_upcoming_listing(self, listing_id: int):
        with self._get_conn() as conn:
            conn.execute("DELETE FROM upcoming_listings WHERE id = ?", (listing_id,))

    def mark_listing_notified(self, listing_id: int):
        with self._get_conn() as conn:
            conn.execute("UPDATE upcoming_listings SET notified = 1 WHERE id = ?", (listing_id,))
