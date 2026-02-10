# Gaussian Channel Trader - Web Application

A full-stack web application for monitoring and trading based on the Gaussian Channel strategy v3.1.

## Features

### 📊 Signal Screener
- **Multi-exchange support**: Binance, MEXC, ByBit, Coinbase, HyperLiquid
- **Multi-timeframe scanning**: 1m, 5m, 15m, 30m, 1h, 4h, 1d, 1w
- **Real-time alerts**: WebSocket-powered live updates
- **Two signal modes**:
  - **All Buy Signals**: Any coin that triggers a buy signal
  - **Virgin Signals Only**: First-ever triggers on coins (highest alpha potential)

### 📋 New Listings Monitor
- **Real-time listing detection**: Automatically detects new coin listings
- **Multi-exchange coverage**: Monitor Binance, MEXC, ByBit, Coinbase, HyperLiquid
- **Listing history**: Track recently listed coins with price performance

### ⏰ Upcoming Listings Tracker
- **Countdown timer**: See exactly when coins will be listed
- **Manual entry**: Add announced listings manually
- **Announcement links**: Direct links to exchange announcements
- **Alerts**: Get notified before listings go live

### 💹 Automated Trading
- **Auto-execute on signals**: Configurable per exchange
- **Position tracking**: Real-time unrealized PnL
- **Manual trading**: Execute trades directly from the dashboard

### 📈 PnL Tracking
- **Per-coin PnL**: Track performance by symbol
- **Total PnL**: Realized + unrealized combined
- **Trade history**: Full audit trail of all trades

### ⚙️ Exchange API Settings
- **Secure configuration**: API keys stored locally
- **Testnet support**: Test with fake money first
- **Connection testing**: Verify credentials before going live

## Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│                         FRONTEND (React)                          │
│    Dashboard │ Signals │ Positions │ PnL │ Settings               │
└────────────────────────────┬─────────────────────────────────────┘
                             │ HTTP/WebSocket
┌────────────────────────────▼─────────────────────────────────────┐
│                       BACKEND (FastAPI)                           │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────┐   │
│  │   REST API  │  │  WebSocket  │  │    Scanner Service      │   │
│  │  /api/*     │  │    /ws      │  │  (background task)      │   │
│  └─────────────┘  └─────────────┘  └─────────────────────────┘   │
│         │                │                     │                  │
│  ┌──────▼────────────────▼─────────────────────▼──────────────┐  │
│  │                     Database (SQLite)                       │  │
│  │   Trades │ Positions │ Signals │ Settings                   │  │
│  └────────────────────────────────────────────────────────────┘  │
│         │                                                        │
│  ┌──────▼────────────────────────────────────────────────────┐   │
│  │                   Exchange Clients                         │   │
│  │              Binance  │  MEXC                              │   │
│  └────────────────────────────────────────────────────────────┘   │
└──────────────────────────────────────────────────────────────────┘
```

## Quick Start

### Prerequisites
- Python 3.10+
- Node.js 18+
- npm or yarn

### 1. Backend Setup

```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Start the server
python main.py
# Or with uvicorn directly:
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

The API will be available at `http://localhost:8000`

### 2. Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Start development server
npm run dev
```

The dashboard will be available at `http://localhost:3000`

### 3. Configure Exchanges

1. Open the dashboard at `http://localhost:3000`
2. Go to **Settings** tab
3. Enter your Binance/MEXC API credentials
4. Enable **Testnet Mode** for testing
5. Click **Test Connection** to verify
6. Save settings

### 4. Start Scanning

1. Go to **Dashboard** tab
2. Select exchanges and timeframes
3. Adjust strategy parameters if needed
4. Click **Start Scanner**

## API Endpoints

### Scanner
- `GET /api/scanner/status` - Get scanner status
- `POST /api/scanner/start` - Start the scanner
- `POST /api/scanner/stop` - Stop the scanner

### Signals
- `GET /api/signals` - Get all signals
- `POST /api/signals/check` - Check specific symbol

### Positions
- `GET /api/positions` - Get all positions
- `GET /api/positions/open` - Get open positions only

### Trades
- `GET /api/trades` - Get trade history
- `POST /api/trades/execute` - Execute manual trade

### PnL
- `GET /api/pnl/total` - Get total PnL
- `GET /api/pnl/by-symbol` - Get PnL breakdown by symbol

### Settings
- `GET /api/settings/exchanges` - Get all exchange settings
- `POST /api/settings/exchanges` - Save exchange settings
- `POST /api/settings/exchanges/{exchange}/test` - Test connection

### WebSocket
- `WS /ws` - Real-time updates for signals, trades, positions

## Strategy Parameters

| Parameter | Default | Description |
|-----------|---------|-------------|
| `poles` | 4 | Number of poles (1-9). Higher = smoother |
| `period` | 144 | Sampling period. Higher = more lag |
| `multiplier` | 1.414 | Band width multiplier |
| `reduced_lag` | false | Enable lag reduction |
| `fast_response` | false | Enable faster signal response |

## Signal Logic

**Long Entry**: Price closes ABOVE upper band (crossover)
**Long Exit**: Price closes BELOW upper band (crossunder)

```
Entry:  close[prev] <= hband[prev] AND close[current] > hband[current]
Exit:   close[prev] >= hband[prev] AND close[current] < hband[current]
```

## Production Deployment

### Backend
```bash
# Install gunicorn
pip install gunicorn

# Run with gunicorn
gunicorn main:app -w 4 -k uvicorn.workers.UvicornWorker -b 0.0.0.0:8000
```

### Frontend
```bash
# Build for production
npm run build

# Serve with nginx or similar
# Point to dist/ folder
```

### Docker (Coming Soon)
```bash
docker-compose up -d
```

## Security Considerations

⚠️ **Important Security Notes**:

1. **Never commit API keys** - Use environment variables or .env files
2. **Use testnet first** - Always test with fake money
3. **Set position limits** - Don't risk more than you can lose
4. **Monitor regularly** - Automated trading still needs oversight
5. **Secure your server** - Use HTTPS, firewall, etc.

## File Structure

```
gaussian_webapp/
├── backend/
│   ├── main.py           # FastAPI app & endpoints
│   ├── strategy.py       # Gaussian Channel logic
│   ├── exchanges.py      # Binance/MEXC clients
│   ├── database.py       # SQLite models & operations
│   ├── scanner.py        # Background scanner service
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── App.jsx       # Main React app
│   │   ├── main.jsx      # Entry point
│   │   └── styles/
│   │       └── main.css  # Dashboard styles
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
└── README.md
```

## Troubleshooting

### "WebSocket disconnected"
- Check if backend is running on port 8000
- Check browser console for errors
- Verify CORS settings

### "Failed to fetch symbols"
- Check internet connection
- Verify exchange API is accessible
- Try with VPN if in restricted region

### "Order failed"
- Check API key permissions
- Verify sufficient balance
- Check if testnet/mainnet matches

### "Scanner not finding signals"
- Verify timeframe is correct
- Check if coins have enough history
- Try adjusting strategy parameters

## License

For personal use. The Gaussian Channel indicator is credited to @DonovanWall.

## Disclaimer

⚠️ **Trading cryptocurrencies involves substantial risk of loss and is not suitable for all investors. Past performance is not indicative of future results. This software is for educational purposes only. Use at your own risk.**
