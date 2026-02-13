"""
Portfolio Tools - Backend Server
Provides REST API and WebSocket connections for the trading dashboard.
"""

import asyncio
import json
from datetime import datetime
from typing import Optional, List, Dict, Any
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from strategies import get_strategy, get_available_strategies, get_strategy_names
from strategies.base import SignalType
from exchanges import Exchange, get_exchange_client
from database import Database, ExchangeSettings, Signal, Position, Trade, UpcomingListing
from scanner import ScannerService, ScanConfig
from listings import ListingsMonitor
from errors import (
    PortfolioToolsError, ExchangeConnectionError, ExchangeNotSupportedError,
    InvalidCredentialsError, SymbolNotFoundError, InsufficientDataError,
    ScannerAlreadyRunningError, ScannerNotRunningError, StrategyNotFoundError,
    TradeExecutionError, InvalidParameterError,
    portfolio_tools_error_handler, generic_error_handler, value_error_handler,
)


# === Pydantic Models ===

class ExchangeSettingsRequest(BaseModel):
    exchange: str
    api_key: str
    api_secret: str
    testnet: bool = True
    enabled: bool = False
    position_size_usdt: float = 100.0
    auto_trade: bool = False


class ScannerConfigRequest(BaseModel):
    exchanges: List[str] = ["binance"]
    timeframes: List[str] = ["1d"]
    quote_asset: str = "USDT"
    scan_interval_seconds: int = 300
    strategy_name: str = "gaussian_channel"
    strategy_params: Dict[str, Any] = {}
    on_every_tick: bool = False


class ManualTradeRequest(BaseModel):
    exchange: str
    symbol: str
    side: str
    quote_amount: Optional[float] = None
    base_amount: Optional[float] = None


class SymbolCheckRequest(BaseModel):
    exchange: str
    symbol: str
    timeframe: str = "1d"
    strategy_name: str = "gaussian_channel"
    strategy_params: Dict[str, Any] = {}
    on_every_tick: bool = False


class UpcomingListingRequest(BaseModel):
    symbol: str
    base_asset: str
    exchange: str
    listing_date: str
    announcement_url: Optional[str] = None
    trading_pairs: str = ""
    notes: str = ""


# === WebSocket Manager ===

class ConnectionManager:
    """Manages WebSocket connections for real-time updates"""

    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception:
                pass


# === Global State ===

db = Database()
manager = ConnectionManager()
scanner: Optional[ScannerService] = None
scanner_task: Optional[asyncio.Task] = None
listings_monitor: Optional[ListingsMonitor] = None


# === App Setup ===

@asynccontextmanager
async def lifespan(app: FastAPI):
    global listings_monitor
    print("Portfolio Tools starting up...")
    listings_monitor = ListingsMonitor()
    yield
    global scanner, scanner_task
    if scanner:
        scanner.stop()
    if scanner_task:
        scanner_task.cancel()
        try:
            await scanner_task
        except asyncio.CancelledError:
            pass
    if listings_monitor:
        await listings_monitor.close()
    print("Portfolio Tools shut down complete")


app = FastAPI(
    title="Portfolio Tools",
    description="Multi-strategy trading dashboard with support for multiple exchanges",
    version="2.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register error handlers
app.add_exception_handler(PortfolioToolsError, portfolio_tools_error_handler)
app.add_exception_handler(ValueError, value_error_handler)


# === Signal Callbacks ===

async def on_signal(signal: Signal):
    await manager.broadcast({"type": "signal", "data": signal.to_dict()})


async def on_trade(trade: Trade):
    await manager.broadcast({"type": "trade", "data": trade.to_dict()})


async def on_position_update(position: Position):
    await manager.broadcast({"type": "position_update", "data": position.to_dict()})


async def on_scanner_log(message: str):
    await manager.broadcast({"type": "scanner_log", "data": {"message": message, "timestamp": datetime.now().isoformat()}})


# === REST API Endpoints ===

@app.get("/")
async def root():
    return {"status": "ok", "service": "Portfolio Tools API", "version": "2.0.0"}


# --- Strategy Endpoints ---

@app.get("/api/strategies")
async def list_strategies():
    """Get all available trading strategies and their parameters."""
    return {"strategies": get_available_strategies()}


# --- Scanner Endpoints ---

@app.get("/api/scanner/status")
async def get_scanner_status():
    global scanner
    return {
        "running": scanner.running if scanner else False,
        "config": {
            "exchanges": scanner.config.exchanges,
            "timeframes": scanner.config.timeframes,
            "strategy_name": scanner.config.strategy_name,
            "strategy_params": scanner.config.strategy_params,
            "scan_interval_seconds": scanner.config.scan_interval_seconds,
        } if scanner else None
    }


@app.post("/api/scanner/start")
async def start_scanner(config: ScannerConfigRequest):
    global scanner, scanner_task

    if scanner and scanner.running:
        raise ScannerAlreadyRunningError()

    available = get_strategy_names()
    if config.strategy_name not in available:
        raise StrategyNotFoundError(config.strategy_name, available)

    scan_config = ScanConfig(
        exchanges=config.exchanges,
        timeframes=config.timeframes,
        quote_asset=config.quote_asset,
        scan_interval_seconds=config.scan_interval_seconds,
        strategy_name=config.strategy_name,
        strategy_params=config.strategy_params,
        on_every_tick=config.on_every_tick,
    )

    scanner = ScannerService(scan_config, db)

    def signal_callback(s):
        asyncio.create_task(on_signal(s))
    def trade_callback(t):
        asyncio.create_task(on_trade(t))
    def position_callback(p):
        asyncio.create_task(on_position_update(p))

    def log_callback(msg):
        asyncio.create_task(on_scanner_log(msg))

    scanner.on_signal = signal_callback
    scanner.on_trade = trade_callback
    scanner.on_position_update = position_callback
    scanner.on_log = log_callback

    scanner_task = asyncio.create_task(scanner.run())

    return {"status": "started", "strategy": config.strategy_name, "config": config.dict()}


@app.post("/api/scanner/stop")
async def stop_scanner():
    global scanner, scanner_task

    if not scanner or not scanner.running:
        raise ScannerNotRunningError()

    scanner.stop()

    # Cancel the running task so asyncio.sleep/gather calls are interrupted immediately
    if scanner_task and not scanner_task.done():
        scanner_task.cancel()
        try:
            await scanner_task
        except asyncio.CancelledError:
            pass

    return {"status": "stopped"}


# --- Signal Endpoints ---

@app.get("/api/signals")
async def get_signals(limit: int = 100, signal_type: str = None, category: str = None):
    signals = db.get_signals(limit, signal_type, category)
    return {"signals": [s.to_dict() for s in signals]}


@app.get("/api/signals/virgin")
async def get_virgin_signals(limit: int = 100):
    signals = db.get_signals(limit, signal_type='LONG_ENTRY', category='VIRGIN')
    return {"signals": [s.to_dict() for s in signals]}


@app.delete("/api/signals")
async def clear_all_signals():
    """Delete all signals from the database."""
    count = db.clear_all_signals()
    return {"status": "cleared", "deleted_count": count}


@app.delete("/api/signals/{signal_id}")
async def delete_signal(signal_id: int):
    """Delete a specific signal by ID."""
    db.delete_signal(signal_id)
    return {"status": "deleted", "id": signal_id}


@app.post("/api/signals/delete-batch")
async def delete_signals_batch(request: dict):
    """Delete multiple signals by IDs."""
    ids = request.get("ids", [])
    if not ids:
        raise InvalidParameterError("No signal IDs provided.")
    db.delete_signals(ids)
    return {"status": "deleted", "deleted_count": len(ids)}


@app.post("/api/signals/check")
async def check_symbol(request: SymbolCheckRequest):
    """Check a specific symbol for current signal status using any strategy."""
    try:
        exchange = Exchange(request.exchange)
    except ValueError:
        raise ExchangeNotSupportedError(request.exchange)

    available = get_strategy_names()
    if request.strategy_name not in available:
        raise StrategyNotFoundError(request.strategy_name, available)

    client = get_exchange_client(exchange)

    try:
        df = await client.get_ohlcv(request.symbol, request.timeframe, limit=1000)
        await client.close()

        if df.empty:
            raise SymbolNotFoundError(request.symbol, request.exchange)

        if len(df) < 30:
            raise InsufficientDataError(request.symbol, len(df), 30)

        strategy = get_strategy(request.strategy_name, **request.strategy_params)
        result = strategy.get_signal(df, request.symbol, request.timeframe,
                                     on_every_tick=request.on_every_tick)

        return result.to_dict()
    except PortfolioToolsError:
        raise
    except Exception as e:
        await client.close()
        raise ExchangeConnectionError(request.exchange, str(e))


# --- Listings Endpoints ---

@app.get("/api/listings/new")
async def get_new_listings(max_days: int = 30, exchanges: str = None):
    global listings_monitor
    exchange_list = exchanges.split(',') if exchanges else ['binance', 'mexc', 'bybit']

    try:
        listings = await listings_monitor.get_all_new_listings(max_days, exchange_list)
        return {"listings": [l.to_dict() for l in listings], "count": len(listings), "exchanges": exchange_list}
    except Exception as e:
        raise ExchangeConnectionError("listings service", str(e))


@app.get("/api/listings/upcoming")
async def get_upcoming_listings(exchange: str = None):
    db_listings = db.get_upcoming_listings(exchange)

    try:
        global listings_monitor
        api_listings = await listings_monitor.get_all_upcoming_listings()

        all_listings = {f"{l.symbol}-{l.exchange}": l.to_dict() for l in db_listings}
        for l in api_listings:
            key = f"{l.symbol}-{l.exchange}"
            if key not in all_listings:
                all_listings[key] = l.to_dict()

        return {"listings": list(all_listings.values()), "count": len(all_listings)}
    except Exception:
        return {
            "listings": [l.to_dict() for l in db_listings],
            "count": len(db_listings),
        }


@app.post("/api/listings/upcoming")
async def add_upcoming_listing(request: UpcomingListingRequest):
    try:
        listing_date = datetime.fromisoformat(request.listing_date.replace('Z', '+00:00'))
    except ValueError:
        raise InvalidParameterError(
            "Invalid listing date format. Please use ISO format (e.g., 2024-12-31T12:00:00)."
        )

    listing = UpcomingListing(
        id=None, symbol=request.symbol.upper(), base_asset=request.base_asset.upper(),
        exchange=request.exchange.lower(), listing_date=listing_date,
        announcement_url=request.announcement_url, trading_pairs=request.trading_pairs,
        source='manual', notes=request.notes, notified=False, created_at=datetime.utcnow()
    )

    listing_id = db.add_upcoming_listing(listing)
    return {"status": "created", "id": listing_id}


@app.delete("/api/listings/upcoming/{listing_id}")
async def delete_upcoming_listing(listing_id: int):
    db.delete_upcoming_listing(listing_id)
    return {"status": "deleted"}


# --- Position Endpoints ---

@app.get("/api/positions")
async def get_positions(status: str = None):
    if status == "open":
        positions = db.get_open_positions()
    else:
        positions = db.get_all_positions()
    return {"positions": [p.to_dict() for p in positions]}


@app.get("/api/positions/open")
async def get_open_positions():
    positions = db.get_open_positions()
    return {"positions": [p.to_dict() for p in positions]}


# --- Trade Endpoints ---

@app.get("/api/trades")
async def get_trades(symbol: str = None, limit: int = 100):
    trades = db.get_trades(symbol, limit)
    return {"trades": [t.to_dict() for t in trades]}


@app.post("/api/trades/execute")
async def execute_manual_trade(request: ManualTradeRequest):
    settings = db.get_exchange_settings(request.exchange)

    if not settings or not settings.api_key:
        raise InvalidCredentialsError(request.exchange)

    try:
        exchange = Exchange(request.exchange)
    except ValueError:
        raise ExchangeNotSupportedError(request.exchange)

    client = get_exchange_client(exchange, settings.api_key, settings.api_secret, settings.testnet)

    try:
        order = await client.place_market_order(
            symbol=request.symbol, side=request.side,
            quote_amount=request.quote_amount, base_amount=request.base_amount
        )
        await client.close()

        if order.success:
            trade = Trade(
                id=None, symbol=request.symbol, exchange=request.exchange,
                side=request.side, quantity=order.quantity, price=order.price,
                quote_amount=request.quote_amount or (order.quantity * order.price),
                order_id=order.order_id, timeframe="manual",
                signal_type="MANUAL", timestamp=datetime.now()
            )
            trade.id = db.add_trade(trade)
            return {"success": True, "trade": trade.to_dict(), "order": order.raw_response}
        else:
            raise TradeExecutionError(request.symbol, order.error or "Unknown error")
    except PortfolioToolsError:
        raise
    except Exception as e:
        await client.close()
        raise TradeExecutionError(request.symbol, str(e))


# --- PnL Endpoints ---

@app.get("/api/pnl/total")
async def get_total_pnl():
    return db.get_total_pnl()


@app.get("/api/pnl/by-symbol")
async def get_pnl_by_symbol():
    return {"pnl": db.get_pnl_by_symbol()}


# --- Exchange Settings Endpoints ---

@app.get("/api/settings/exchanges")
async def get_exchange_settings():
    settings = db.get_all_exchange_settings()
    return {"settings": [s.to_dict() for s in settings]}


@app.get("/api/settings/exchanges/{exchange}")
async def get_exchange_setting(exchange: str):
    settings = db.get_exchange_settings(exchange)
    if not settings:
        return {"settings": None}
    return {"settings": settings.to_dict()}


@app.post("/api/settings/exchanges")
async def save_exchange_settings(request: ExchangeSettingsRequest):
    settings = ExchangeSettings(
        id=None, exchange=request.exchange, api_key=request.api_key,
        api_secret=request.api_secret, testnet=request.testnet,
        enabled=request.enabled, position_size_usdt=request.position_size_usdt,
        auto_trade=request.auto_trade
    )
    db.save_exchange_settings(settings)
    return {"status": "saved"}


@app.post("/api/settings/exchanges/{exchange}/test")
async def test_exchange_connection(exchange: str):
    settings = db.get_exchange_settings(exchange)

    if not settings or not settings.api_key:
        raise InvalidCredentialsError(exchange)

    try:
        ex = Exchange(exchange)
        client = get_exchange_client(ex, settings.api_key, settings.api_secret, settings.testnet)
        balances = await client.get_balances()
        await client.close()

        return {"success": True, "testnet": settings.testnet, "balances": balances}
    except Exception as e:
        raise ExchangeConnectionError(exchange, str(e))


# --- Symbols Endpoint ---

@app.get("/api/symbols/{exchange}")
async def get_symbols(exchange: str, quote_asset: str = "USDT"):
    try:
        ex = Exchange(exchange)
    except ValueError:
        raise ExchangeNotSupportedError(exchange)

    try:
        client = get_exchange_client(ex)
        symbols = await client.get_symbols(quote_asset)
        await client.close()

        return {
            "exchange": exchange,
            "quote_asset": quote_asset,
            "count": len(symbols),
            "symbols": [s.symbol for s in symbols.values()]
        }
    except Exception as e:
        raise ExchangeConnectionError(exchange, str(e))


@app.get("/api/exchanges")
async def get_supported_exchanges():
    return {
        "exchanges": [
            {"id": "binance", "name": "Binance", "has_api": True},
            {"id": "mexc", "name": "MEXC", "has_api": True},
            {"id": "bybit", "name": "ByBit", "has_api": True},
            {"id": "coinbase", "name": "Coinbase", "has_api": True},
            {"id": "hyperliquid", "name": "HyperLiquid", "has_api": True},
        ]
    }


# --- WebSocket Endpoint ---

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)

    upcoming = db.get_upcoming_listings()
    strategies = get_available_strategies()

    await websocket.send_json({
        "type": "init",
        "data": {
            "scanner_running": scanner.running if scanner else False,
            "open_positions": [p.to_dict() for p in db.get_open_positions()],
            "recent_signals": [s.to_dict() for s in db.get_signals(limit=20)],
            "virgin_signals": [s.to_dict() for s in db.get_signals(limit=10, category='VIRGIN')],
            "pnl": db.get_total_pnl(),
            "upcoming_listings": [l.to_dict() for l in upcoming],
            "strategies": strategies,
        }
    })

    try:
        while True:
            data = await websocket.receive_text()
            try:
                message = json.loads(data)
                if message.get("type") == "ping":
                    await websocket.send_json({"type": "pong"})
            except json.JSONDecodeError:
                pass
    except WebSocketDisconnect:
        manager.disconnect(websocket)


# === Main Entry Point ===

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
