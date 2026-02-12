"""
FastAPI Backend Server
Provides REST API and WebSocket connections for the trading dashboard
"""

import asyncio
import json
from datetime import datetime
from typing import Optional, List, Dict, Any
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from strategy import StrategyParams, GaussianChannel
from exchanges import Exchange, get_exchange_client
from database import Database, ExchangeSettings, Signal, Position, Trade
from scanner import ScannerService, ScanConfig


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
    poles: int = 4
    period: int = 144
    multiplier: float = 1.414
    reduced_lag: bool = False
    fast_response: bool = False


class ManualTradeRequest(BaseModel):
    exchange: str
    symbol: str
    side: str  # BUY or SELL
    quote_amount: Optional[float] = None
    base_amount: Optional[float] = None


class SymbolCheckRequest(BaseModel):
    exchange: str
    symbol: str
    timeframe: str = "1d"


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
        """Send message to all connected clients"""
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


# === App Setup ===

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    print("Starting up...")
    yield
    # Shutdown
    global scanner, scanner_task
    if scanner:
        scanner.stop()
    if scanner_task:
        scanner_task.cancel()
        try:
            await scanner_task
        except asyncio.CancelledError:
            pass
    print("Shut down complete")


app = FastAPI(
    title="Gaussian Channel Trader",
    description="Trading dashboard with Gaussian Channel strategy signals",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# === Signal Callbacks ===

async def on_signal(signal: Signal):
    await manager.broadcast({
        "type": "signal",
        "data": signal.to_dict()
    })


async def on_trade(trade: Trade):
    await manager.broadcast({
        "type": "trade",
        "data": trade.to_dict()
    })


async def on_position_update(position: Position):
    await manager.broadcast({
        "type": "position_update",
        "data": position.to_dict()
    })


# === REST API Endpoints ===

@app.get("/")
async def root():
    return {"status": "ok", "service": "Gaussian Channel Trader API"}


# --- Scanner Endpoints ---

@app.get("/api/scanner/status")
async def get_scanner_status():
    global scanner
    return {
        "running": scanner.running if scanner else False,
        "config": scanner.config.__dict__ if scanner else None
    }


@app.post("/api/scanner/start")
async def start_scanner(config: ScannerConfigRequest, background_tasks: BackgroundTasks):
    global scanner, scanner_task
    
    if scanner and scanner.running:
        raise HTTPException(400, "Scanner already running")
    
    strategy_params = StrategyParams(
        poles=config.poles,
        period=config.period,
        multiplier=config.multiplier,
        reduced_lag=config.reduced_lag,
        fast_response=config.fast_response
    )
    
    scan_config = ScanConfig(
        exchanges=config.exchanges,
        timeframes=config.timeframes,
        quote_asset=config.quote_asset,
        scan_interval_seconds=config.scan_interval_seconds,
        strategy_params=strategy_params
    )
    
    scanner = ScannerService(scan_config, db)
    
    # Set callbacks - wrap async callbacks
    def signal_callback(s):
        asyncio.create_task(on_signal(s))
    def trade_callback(t):
        asyncio.create_task(on_trade(t))
    def position_callback(p):
        asyncio.create_task(on_position_update(p))
    
    scanner.on_signal = signal_callback
    scanner.on_trade = trade_callback
    scanner.on_position_update = position_callback
    
    # Start scanner in background
    scanner_task = asyncio.create_task(scanner.run())
    
    return {"status": "started", "config": config.dict()}


@app.post("/api/scanner/stop")
async def stop_scanner():
    global scanner, scanner_task
    
    if not scanner or not scanner.running:
        raise HTTPException(400, "Scanner not running")
    
    scanner.stop()
    
    return {"status": "stopped"}


# --- Signal Endpoints ---

@app.get("/api/signals")
async def get_signals(limit: int = 100, signal_type: str = None):
    signals = db.get_signals(limit, signal_type)
    return {"signals": [s.to_dict() for s in signals]}


@app.post("/api/signals/check")
async def check_symbol(request: SymbolCheckRequest):
    """Check a specific symbol for current signal status"""
    exchange = Exchange(request.exchange)
    client = get_exchange_client(exchange)
    
    try:
        df = await client.get_ohlcv(request.symbol, request.timeframe, limit=1000)
        await client.close()
        
        if df.empty:
            raise HTTPException(404, f"No data found for {request.symbol}")
        
        gc = GaussianChannel()
        result = gc.get_signal(df, request.symbol, request.timeframe)
        
        return result.to_dict()
    except Exception as e:
        await client.close()
        raise HTTPException(500, str(e))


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
    """Execute a manual trade"""
    settings = db.get_exchange_settings(request.exchange)
    
    if not settings or not settings.api_key:
        raise HTTPException(400, f"No API credentials configured for {request.exchange}")
    
    exchange = Exchange(request.exchange)
    client = get_exchange_client(exchange, settings.api_key, settings.api_secret, settings.testnet)
    
    try:
        order = await client.place_market_order(
            symbol=request.symbol,
            side=request.side,
            quote_amount=request.quote_amount,
            base_amount=request.base_amount
        )
        await client.close()
        
        if order.success:
            # Record trade
            trade = Trade(
                id=None,
                symbol=request.symbol,
                exchange=request.exchange,
                side=request.side,
                quantity=order.quantity,
                price=order.price,
                quote_amount=request.quote_amount or (order.quantity * order.price),
                order_id=order.order_id,
                timeframe="manual",
                signal_type="MANUAL",
                timestamp=datetime.now()
            )
            trade.id = db.add_trade(trade)
            
            return {"success": True, "trade": trade.to_dict(), "order": order.raw_response}
        else:
            raise HTTPException(400, order.error)
    except Exception as e:
        await client.close()
        raise HTTPException(500, str(e))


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
        id=None,
        exchange=request.exchange,
        api_key=request.api_key,
        api_secret=request.api_secret,
        testnet=request.testnet,
        enabled=request.enabled,
        position_size_usdt=request.position_size_usdt,
        auto_trade=request.auto_trade
    )
    db.save_exchange_settings(settings)
    return {"status": "saved"}


@app.post("/api/settings/exchanges/{exchange}/test")
async def test_exchange_connection(exchange: str):
    """Test if exchange API credentials are valid"""
    settings = db.get_exchange_settings(exchange)
    
    if not settings or not settings.api_key:
        raise HTTPException(400, "No API credentials configured")
    
    try:
        ex = Exchange(exchange)
        client = get_exchange_client(ex, settings.api_key, settings.api_secret, settings.testnet)
        balances = await client.get_balances()
        await client.close()
        
        return {
            "success": True,
            "testnet": settings.testnet,
            "balances": balances
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


# --- Symbols Endpoint ---

@app.get("/api/symbols/{exchange}")
async def get_symbols(exchange: str, quote_asset: str = "USDT"):
    """Get all available trading pairs for an exchange"""
    try:
        ex = Exchange(exchange)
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
        raise HTTPException(500, str(e))


# --- WebSocket Endpoint ---

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    
    # Send initial state
    await websocket.send_json({
        "type": "init",
        "data": {
            "scanner_running": scanner.running if scanner else False,
            "open_positions": [p.to_dict() for p in db.get_open_positions()],
            "recent_signals": [s.to_dict() for s in db.get_signals(limit=20)],
            "pnl": db.get_total_pnl()
        }
    })
    
    try:
        while True:
            # Keep connection alive and listen for commands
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
