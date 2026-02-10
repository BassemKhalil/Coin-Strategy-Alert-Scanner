"""
Database Models and Operations
SQLite-based storage for trades, positions, and settings
"""

import sqlite3
import json
from datetime import datetime
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, asdict
from contextlib import contextmanager
from pathlib import Path


DB_PATH = Path(__file__).parent / "gaussian_trader.db"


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
    status: str = "OPEN"  # OPEN, CLOSED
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
    
    def to_dict(self) -> dict:
        d = asdict(self)
        d['timestamp'] = self.timestamp.isoformat()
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
        # Mask the secret
        d['api_secret'] = '***' + d['api_secret'][-4:] if d['api_secret'] else ''
        return d


class Database:
    """Database manager for the trading app"""
    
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
                    price REAL NOT NULL,
                    hband REAL NOT NULL,
                    lband REAL NOT NULL,
                    filter_value REAL NOT NULL,
                    is_first_trigger INTEGER DEFAULT 0,
                    timestamp TEXT NOT NULL,
                    executed INTEGER DEFAULT 0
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
                
                CREATE TABLE IF NOT EXISTS app_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT
                );
                
                CREATE INDEX IF NOT EXISTS idx_trades_symbol ON trades(symbol);
                CREATE INDEX IF NOT EXISTS idx_positions_symbol ON positions(symbol);
                CREATE INDEX IF NOT EXISTS idx_positions_status ON positions(status);
                CREATE INDEX IF NOT EXISTS idx_signals_symbol ON signals(symbol);
                CREATE INDEX IF NOT EXISTS idx_signals_timestamp ON signals(timestamp);
            """)
    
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
                INSERT INTO signals (symbol, exchange, timeframe, signal_type, price, 
                                    hband, lband, filter_value, is_first_trigger, timestamp, executed)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (signal.symbol, signal.exchange, signal.timeframe, signal.signal_type,
                  signal.price, signal.hband, signal.lband, signal.filter_value,
                  1 if signal.is_first_trigger else 0, signal.timestamp.isoformat(),
                  1 if signal.executed else 0))
            return cursor.lastrowid
    
    def get_signals(self, limit: int = 100, signal_type: str = None) -> List[Signal]:
        with self._get_conn() as conn:
            if signal_type:
                rows = conn.execute(
                    "SELECT * FROM signals WHERE signal_type = ? ORDER BY timestamp DESC LIMIT ?",
                    (signal_type, limit)
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM signals ORDER BY timestamp DESC LIMIT ?",
                    (limit,)
                ).fetchall()
            
            return [Signal(
                id=r['id'], symbol=r['symbol'], exchange=r['exchange'],
                timeframe=r['timeframe'], signal_type=r['signal_type'],
                price=r['price'], hband=r['hband'], lband=r['lband'],
                filter_value=r['filter_value'], is_first_trigger=bool(r['is_first_trigger']),
                timestamp=datetime.fromisoformat(r['timestamp']),
                executed=bool(r['executed'])
            ) for r in rows]
    
    def mark_signal_executed(self, signal_id: int):
        with self._get_conn() as conn:
            conn.execute("UPDATE signals SET executed = 1 WHERE id = ?", (signal_id,))
    
    def has_signal_for_candle(self, symbol: str, timeframe: str, candle_time: datetime) -> bool:
        """Check if we already recorded a signal for this candle"""
        with self._get_conn() as conn:
            row = conn.execute("""
                SELECT COUNT(*) as cnt FROM signals 
                WHERE symbol = ? AND timeframe = ? AND timestamp >= ?
            """, (symbol, timeframe, candle_time.isoformat())).fetchone()
            return row['cnt'] > 0
    
    # === Exchange Settings ===
    
    def save_exchange_settings(self, settings: ExchangeSettings):
        with self._get_conn() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO exchange_settings 
                (exchange, api_key, api_secret, testnet, enabled, position_size_usdt, auto_trade)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (settings.exchange, settings.api_key, settings.api_secret,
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
                    api_key=row['api_key'] or "", api_secret=row['api_secret'] or "",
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
                api_key=r['api_key'] or "", api_secret=r['api_secret'] or "",
                testnet=bool(r['testnet']), enabled=bool(r['enabled']),
                position_size_usdt=r['position_size_usdt'],
                auto_trade=bool(r['auto_trade'])
            ) for r in rows]
    
    # === PnL Calculations ===
    
    def get_total_pnl(self) -> Dict[str, float]:
        with self._get_conn() as conn:
            # Realized PnL from closed positions
            realized = conn.execute(
                "SELECT COALESCE(SUM(realized_pnl), 0) as total FROM positions WHERE status = 'CLOSED'"
            ).fetchone()['total']
            
            # Unrealized PnL from open positions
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
                "SELECT value FROM app_settings WHERE key = ?",
                (key,)
            ).fetchone()
            
            if row:
                return json.loads(row['value'])
            return default
