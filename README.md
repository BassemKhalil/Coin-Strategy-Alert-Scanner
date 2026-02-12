# Portfolio Tools - Multi-Strategy Trading Dashboard

A full-stack web application for monitoring and trading across multiple exchanges using pluggable trading strategies.

## Features

### Multi-Strategy Support
- **Gaussian Channel v3.1** - Original strategy using cascaded EMA approximation
- **RSI (Relative Strength Index)** - Oversold/overbought crossover signals
- **MACD Crossover** - Moving average convergence/divergence signals
- **Bollinger Bands Breakout** - Price breakout above/below bands
- **EMA Crossover** - Fast/slow exponential moving average crossover
- **Pluggable architecture** - Add custom strategies by extending `BaseStrategy`

### Signal Screener
- **Multi-exchange support**: Binance, MEXC, ByBit, Coinbase, HyperLiquid
- **Multi-timeframe scanning**: 1m, 5m, 15m, 30m, 1h, 4h, 1d, 1w
- **Real-time alerts**: WebSocket-powered live updates
- **Two signal modes**:
  - **All Buy Signals**: Any coin that triggers a buy signal
  - **Virgin Signals Only**: First-ever triggers on coins (highest alpha potential)

### New Listings Monitor
- Real-time listing detection across exchanges
- Listing history with price performance tracking

### Upcoming Listings Tracker
- Countdown timers for announced listings
- Manual entry with announcement links

### Automated Trading
- Auto-execute on signals (configurable per exchange)
- Real-time position tracking with unrealized PnL

### Security
- **Encrypted API keys** at rest using Fernet (AES-128-CBC) symmetric encryption
- Masked keys in API responses (shows `***` + last 4 chars)

### Error Handling
- User-friendly error messages instead of raw HTTP codes
- Custom exception hierarchy with context-aware messages
- Frontend error banner with dismiss functionality

## Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│                      FRONTEND (React 18 + Vite 5)                │
│  Components │ Pages │ Hooks │ Config                             │
└───────────────────────────┬──────────────────────────────────────┘
                            │ HTTP/WebSocket
┌───────────────────────────▼──────────────────────────────────────┐
│                     BACKEND (FastAPI + Python 3.10+)              │
│  ┌─────────────┐  ┌───────────┐  ┌──────────────────────────┐   │
│  │  REST API   │  │ WebSocket │  │   Scanner Service        │   │
│  │  /api/*     │  │   /ws     │  │   (background task)      │   │
│  └─────────────┘  └───────────┘  └──────────────────────────┘   │
│         │              │                    │                     │
│  ┌──────▼──────────────▼────────────────────▼────────────────┐  │
│  │                  Strategy Registry                         │  │
│  │  Gaussian │ RSI │ MACD │ Bollinger │ EMA │ Custom...      │  │
│  └────────────────────────────────────────────────────────────┘  │
│         │                                                        │
│  ┌──────▼────────────────────────────────────────────────────┐  │
│  │          Database (SQLite) + Encryption Layer              │  │
│  │   Trades │ Positions │ Signals │ Settings (encrypted)     │  │
│  └────────────────────────────────────────────────────────────┘  │
│         │                                                        │
│  ┌──────▼────────────────────────────────────────────────────┐  │
│  │                  Exchange Clients                          │  │
│  │   Binance │ MEXC │ ByBit │ Coinbase │ HyperLiquid        │  │
│  └────────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────────┘
```

## Quick Start

### Prerequisites
- Python 3.10+
- Node.js 18+
- npm

### 1. Backend Setup

```bash
cd backend
pip install -r requirements.txt
python main.py
```

The API will be available at `http://localhost:8000`

### 2. Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

The dashboard will be available at `http://localhost:3000`

### 3. Configure Exchanges

1. Open the dashboard at `http://localhost:3000`
2. Go to **Settings** tab
3. Enter your exchange API credentials
4. Enable **Testnet Mode** for testing
5. Click **Test Connection** to verify
6. Save settings

### 4. Start Scanning

1. Go to **Dashboard** tab
2. Select a **strategy** from the dropdown
3. Configure strategy parameters
4. Select exchanges and timeframes
5. Click **Start Scanner**

## Running Tests

### Backend Tests (pytest)

```bash
cd backend
python -m pytest tests/ -v
```

117 tests covering:
- Strategy registry and all 5 strategy implementations
- Database CRUD operations (trades, positions, signals, settings)
- API key encryption/decryption
- Error handling module
- FastAPI REST endpoints

### Frontend Tests (vitest)

```bash
cd frontend
npm test
```

31 tests covering:
- Common UI components (StatusBadge, Card, Tabs, PnLCard, ErrorMessage)
- SignalRow and PositionRow components
- API utility function (error handling, request forwarding)

## API Endpoints

### Strategies
- `GET /api/strategies` - List all available strategies with parameters

### Scanner
- `GET /api/scanner/status` - Get scanner status
- `POST /api/scanner/start` - Start scanner with strategy config
- `POST /api/scanner/stop` - Stop the scanner

### Signals
- `GET /api/signals` - Get all signals (filterable)
- `GET /api/signals/virgin` - Get virgin signals only
- `POST /api/signals/check` - Check specific symbol with any strategy

### Positions & Trades
- `GET /api/positions/open` - Get open positions
- `GET /api/trades` - Get trade history
- `POST /api/trades/execute` - Execute manual trade
- `GET /api/pnl/total` - Get total PnL

### Settings
- `GET /api/settings/exchanges` - Get all exchange settings
- `POST /api/settings/exchanges` - Save exchange settings
- `POST /api/settings/exchanges/{exchange}/test` - Test connection

### WebSocket
- `WS /ws` - Real-time updates (signals, trades, positions)

## Adding Custom Strategies

Create a new file in `backend/strategies/` extending `BaseStrategy`:

```python
from strategies.base import BaseStrategy, StrategyParameter, SignalType

class MyStrategy(BaseStrategy):
    @property
    def name(self): return "my_strategy"

    @property
    def display_name(self): return "My Custom Strategy"

    @property
    def description(self): return "Description of what it does"

    @property
    def parameters(self):
        return [StrategyParameter("period", "Period", "int", 20, 5, 200)]

    def calculate(self, df):
        # Add 'signal' column: 1=LONG_ENTRY, -1=LONG_EXIT, 0=NONE
        ...

    def _extract_indicators(self, last_row):
        return {"my_indicator": float(last_row.get("my_col", 0))}

    def _get_position_status(self, last_row):
        return "neutral"
```

Then register it in `backend/strategies/__init__.py`:
```python
from strategies.my_strategy import MyStrategy
register_strategy(MyStrategy)
```

## File Structure

```
├── backend/
│   ├── main.py              # FastAPI app & REST endpoints
│   ├── scanner.py            # Background scanner service
│   ├── database.py           # SQLite models & operations
│   ├── exchanges.py          # Multi-exchange clients
│   ├── encryption.py         # Fernet encryption for API keys
│   ├── errors.py             # Custom exception hierarchy
│   ├── listings.py           # New/upcoming listing monitor
│   ├── strategy.py           # Backward-compat shim
│   ├── strategies/
│   │   ├── __init__.py       # Strategy registry
│   │   ├── base.py           # Abstract base class
│   │   ├── gaussian_channel.py
│   │   ├── rsi_strategy.py
│   │   ├── macd_strategy.py
│   │   ├── bollinger_bands.py
│   │   └── ema_crossover.py
│   ├── tests/
│   │   ├── conftest.py       # Shared test fixtures
│   │   ├── test_strategies.py
│   │   ├── test_database.py
│   │   ├── test_encryption.py
│   │   ├── test_errors.py
│   │   └── test_api.py
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── App.jsx           # Root shell component
│   │   ├── main.jsx          # Entry point
│   │   ├── config.js         # Constants
│   │   ├── hooks/
│   │   │   ├── useApi.js     # API fetch wrapper
│   │   │   └── useWebSocket.js
│   │   ├── components/
│   │   │   ├── Common.jsx    # StatusBadge, Card, Tabs, PnLCard, ErrorMessage
│   │   │   ├── SignalRow.jsx
│   │   │   ├── PositionRow.jsx
│   │   │   ├── ListingRows.jsx
│   │   │   ├── ScannerControls.jsx
│   │   │   ├── SymbolChecker.jsx
│   │   │   └── ExchangeSettings.jsx
│   │   ├── pages/
│   │   │   ├── Dashboard.jsx
│   │   │   ├── SignalsPage.jsx
│   │   │   ├── ListingsPage.jsx
│   │   │   ├── PositionsPage.jsx
│   │   │   └── SettingsPage.jsx
│   │   ├── styles/
│   │   │   └── main.css
│   │   └── test/
│   │       └── setup.js
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
└── README.md
```

## Disclaimer

Trading cryptocurrencies involves substantial risk of loss. This software is for educational purposes only. Use at your own risk.
