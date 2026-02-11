"""
Tests for the FastAPI endpoints.
Uses httpx async client for testing.
"""

import os
import sys
import pytest
from unittest.mock import patch, MagicMock, AsyncMock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from httpx import AsyncClient, ASGITransport
from main import app


@pytest.fixture
def anyio_backend():
    return 'asyncio'


@pytest.mark.anyio
async def test_root():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["service"] == "Portfolio Tools API"
    assert data["version"] == "2.0.0"


@pytest.mark.anyio
async def test_get_strategies():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/strategies")
    assert response.status_code == 200
    data = response.json()
    assert "strategies" in data
    names = [s["name"] for s in data["strategies"]]
    assert "gaussian_channel" in names
    assert "rsi" in names
    assert "macd" in names
    assert "bollinger_bands" in names
    assert "ema_crossover" in names


@pytest.mark.anyio
async def test_scanner_status_not_running():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/scanner/status")
    assert response.status_code == 200
    data = response.json()
    assert data["running"] is False


@pytest.mark.anyio
async def test_stop_scanner_when_not_running():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/api/scanner/stop")
    assert response.status_code == 409
    data = response.json()
    assert data["code"] == "SCANNER_NOT_RUNNING"


@pytest.mark.anyio
async def test_start_scanner_invalid_strategy():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/api/scanner/start", json={
            "strategy_name": "nonexistent_strategy",
            "exchanges": ["binance"],
            "timeframes": ["1d"],
        })
    assert response.status_code == 400
    data = response.json()
    assert data["code"] == "STRATEGY_NOT_FOUND"


@pytest.mark.anyio
async def test_get_signals():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/signals?limit=10")
    assert response.status_code == 200
    data = response.json()
    assert "signals" in data


@pytest.mark.anyio
async def test_get_virgin_signals():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/signals/virgin?limit=5")
    assert response.status_code == 200
    data = response.json()
    assert "signals" in data


@pytest.mark.anyio
async def test_get_positions():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/positions/open")
    assert response.status_code == 200
    data = response.json()
    assert "positions" in data


@pytest.mark.anyio
async def test_get_trades():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/trades?limit=10")
    assert response.status_code == 200
    data = response.json()
    assert "trades" in data


@pytest.mark.anyio
async def test_get_total_pnl():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/pnl/total")
    assert response.status_code == 200
    data = response.json()
    assert "realized_pnl" in data
    assert "unrealized_pnl" in data
    assert "total_pnl" in data


@pytest.mark.anyio
async def test_get_supported_exchanges():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/exchanges")
    assert response.status_code == 200
    data = response.json()
    assert len(data["exchanges"]) == 5
    exchange_ids = [e["id"] for e in data["exchanges"]]
    assert "binance" in exchange_ids
    assert "mexc" in exchange_ids


@pytest.mark.anyio
async def test_get_exchange_settings():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/settings/exchanges")
    assert response.status_code == 200
    data = response.json()
    assert "settings" in data


@pytest.mark.anyio
async def test_execute_trade_missing_credentials():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/api/trades/execute", json={
            "exchange": "binance",
            "symbol": "BTCUSDT",
            "side": "BUY",
            "quote_amount": 100,
        })
    assert response.status_code == 400
    data = response.json()
    assert data["code"] == "MISSING_CREDENTIALS"


@pytest.mark.anyio
async def test_check_symbol_invalid_exchange():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/api/signals/check", json={
            "exchange": "kraken",
            "symbol": "BTCUSDT",
        })
    assert response.status_code == 400


@pytest.mark.anyio
async def test_check_symbol_invalid_strategy():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/api/signals/check", json={
            "exchange": "binance",
            "symbol": "BTCUSDT",
            "strategy_name": "nonexistent",
        })
    assert response.status_code == 400
    data = response.json()
    assert data["code"] == "STRATEGY_NOT_FOUND"


@pytest.mark.anyio
async def test_add_upcoming_listing_invalid_date():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/api/listings/upcoming", json={
            "symbol": "NEWCOIN",
            "base_asset": "NEWCOIN",
            "exchange": "binance",
            "listing_date": "not-a-date",
        })
    assert response.status_code == 400
    data = response.json()
    assert data["code"] == "INVALID_PARAMETER"
