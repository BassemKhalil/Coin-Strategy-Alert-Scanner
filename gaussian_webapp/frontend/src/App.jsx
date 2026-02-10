import React, { useState, useEffect, useCallback, useRef } from 'react';

// ============================================
// CONFIGURATION
// ============================================

const API_BASE = 'http://localhost:8000';
const WS_URL = 'ws://localhost:8000/ws';

// ============================================
// CUSTOM HOOKS
// ============================================

function useWebSocket(onMessage) {
  const wsRef = useRef(null);
  const [connected, setConnected] = useState(false);

  useEffect(() => {
    const connect = () => {
      const ws = new WebSocket(WS_URL);
      
      ws.onopen = () => {
        setConnected(true);
        console.log('WebSocket connected');
      };
      
      ws.onmessage = (event) => {
        const data = JSON.parse(event.data);
        onMessage(data);
      };
      
      ws.onclose = () => {
        setConnected(false);
        console.log('WebSocket disconnected, reconnecting...');
        setTimeout(connect, 3000);
      };
      
      ws.onerror = (error) => {
        console.error('WebSocket error:', error);
      };
      
      wsRef.current = ws;
    };

    connect();

    return () => {
      if (wsRef.current) {
        wsRef.current.close();
      }
    };
  }, [onMessage]);

  return { connected, ws: wsRef.current };
}

async function api(endpoint, options = {}) {
  const response = await fetch(`${API_BASE}${endpoint}`, {
    headers: { 'Content-Type': 'application/json', ...options.headers },
    ...options,
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(error.detail || response.statusText);
  }
  return response.json();
}

// ============================================
// COMPONENTS
// ============================================

function StatusBadge({ active, label }) {
  return (
    <span className={`status-badge ${active ? 'active' : 'inactive'}`}>
      <span className="status-dot"></span>
      {label}
    </span>
  );
}

function Card({ title, children, className = '', actions }) {
  return (
    <div className={`card ${className}`}>
      <div className="card-header">
        <h3>{title}</h3>
        {actions && <div className="card-actions">{actions}</div>}
      </div>
      <div className="card-body">{children}</div>
    </div>
  );
}

function SignalRow({ signal }) {
  const isEntry = signal.signal_type === 'LONG_ENTRY';
  return (
    <tr className={isEntry ? 'signal-entry' : 'signal-exit'}>
      <td>
        <span className="symbol">{signal.symbol}</span>
        {signal.is_first_trigger && <span className="virgin-badge">FIRST</span>}
      </td>
      <td>{signal.exchange}</td>
      <td>{signal.timeframe}</td>
      <td>
        <span className={`signal-type ${isEntry ? 'buy' : 'sell'}`}>
          {isEntry ? '▲ LONG' : '▼ EXIT'}
        </span>
      </td>
      <td className="price">${signal.price.toFixed(6)}</td>
      <td className="timestamp">{new Date(signal.timestamp).toLocaleString()}</td>
      <td>
        <StatusBadge active={signal.executed} label={signal.executed ? 'Executed' : 'Pending'} />
      </td>
    </tr>
  );
}

function PositionRow({ position }) {
  const pnlClass = position.unrealized_pnl >= 0 ? 'profit' : 'loss';
  return (
    <tr>
      <td><span className="symbol">{position.symbol}</span></td>
      <td>{position.exchange}</td>
      <td>{position.timeframe}</td>
      <td className="quantity">{position.quantity.toFixed(6)}</td>
      <td className="price">${position.entry_price.toFixed(6)}</td>
      <td className="price">${position.current_price.toFixed(6)}</td>
      <td className={`pnl ${pnlClass}`}>
        ${position.unrealized_pnl.toFixed(2)}
        <span className="pnl-pct">({position.unrealized_pnl_pct.toFixed(2)}%)</span>
      </td>
    </tr>
  );
}

function PnLCard({ pnl }) {
  const totalClass = pnl.total_pnl >= 0 ? 'profit' : 'loss';
  return (
    <div className="pnl-card">
      <div className="pnl-row">
        <div className="pnl-item">
          <span className="pnl-label">Realized PnL</span>
          <span className={`pnl-value ${pnl.realized_pnl >= 0 ? 'profit' : 'loss'}`}>
            ${pnl.realized_pnl.toFixed(2)}
          </span>
        </div>
        <div className="pnl-item">
          <span className="pnl-label">Unrealized PnL</span>
          <span className={`pnl-value ${pnl.unrealized_pnl >= 0 ? 'profit' : 'loss'}`}>
            ${pnl.unrealized_pnl.toFixed(2)}
          </span>
        </div>
        <div className="pnl-item total">
          <span className="pnl-label">Total PnL</span>
          <span className={`pnl-value ${totalClass}`}>
            ${pnl.total_pnl.toFixed(2)}
          </span>
        </div>
      </div>
    </div>
  );
}

function ScannerControls({ config, setConfig, running, onStart, onStop }) {
  const timeframes = ['1m', '5m', '15m', '30m', '1h', '4h', '1d', '1w'];
  const exchanges = ['binance', 'mexc'];

  return (
    <div className="scanner-controls">
      <div className="control-group">
        <label>Exchanges</label>
        <div className="checkbox-group">
          {exchanges.map(ex => (
            <label key={ex} className="checkbox-label">
              <input
                type="checkbox"
                checked={config.exchanges.includes(ex)}
                onChange={(e) => {
                  if (e.target.checked) {
                    setConfig({ ...config, exchanges: [...config.exchanges, ex] });
                  } else {
                    setConfig({ ...config, exchanges: config.exchanges.filter(x => x !== ex) });
                  }
                }}
                disabled={running}
              />
              {ex.toUpperCase()}
            </label>
          ))}
        </div>
      </div>

      <div className="control-group">
        <label>Timeframes</label>
        <div className="checkbox-group">
          {timeframes.map(tf => (
            <label key={tf} className="checkbox-label">
              <input
                type="checkbox"
                checked={config.timeframes.includes(tf)}
                onChange={(e) => {
                  if (e.target.checked) {
                    setConfig({ ...config, timeframes: [...config.timeframes, tf] });
                  } else {
                    setConfig({ ...config, timeframes: config.timeframes.filter(x => x !== tf) });
                  }
                }}
                disabled={running}
              />
              {tf}
            </label>
          ))}
        </div>
      </div>

      <div className="control-row">
        <div className="control-group">
          <label>Scan Interval (sec)</label>
          <input
            type="number"
            value={config.scan_interval_seconds}
            onChange={(e) => setConfig({ ...config, scan_interval_seconds: parseInt(e.target.value) })}
            disabled={running}
            min={30}
          />
        </div>
        
        <div className="control-group">
          <label>Poles</label>
          <input
            type="number"
            value={config.poles}
            onChange={(e) => setConfig({ ...config, poles: parseInt(e.target.value) })}
            disabled={running}
            min={1}
            max={9}
          />
        </div>

        <div className="control-group">
          <label>Period</label>
          <input
            type="number"
            value={config.period}
            onChange={(e) => setConfig({ ...config, period: parseInt(e.target.value) })}
            disabled={running}
            min={2}
          />
        </div>

        <div className="control-group">
          <label>Multiplier</label>
          <input
            type="number"
            step="0.001"
            value={config.multiplier}
            onChange={(e) => setConfig({ ...config, multiplier: parseFloat(e.target.value) })}
            disabled={running}
          />
        </div>
      </div>

      <div className="control-row">
        <label className="checkbox-label">
          <input
            type="checkbox"
            checked={config.reduced_lag}
            onChange={(e) => setConfig({ ...config, reduced_lag: e.target.checked })}
            disabled={running}
          />
          Reduced Lag Mode
        </label>
        <label className="checkbox-label">
          <input
            type="checkbox"
            checked={config.fast_response}
            onChange={(e) => setConfig({ ...config, fast_response: e.target.checked })}
            disabled={running}
          />
          Fast Response Mode
        </label>
      </div>

      <div className="scanner-actions">
        {!running ? (
          <button className="btn btn-primary" onClick={onStart}>
            ▶ Start Scanner
          </button>
        ) : (
          <button className="btn btn-danger" onClick={onStop}>
            ■ Stop Scanner
          </button>
        )}
      </div>
    </div>
  );
}

function ExchangeSettings({ exchange, settings, onSave, onTest }) {
  const [form, setForm] = useState({
    api_key: settings?.api_key || '',
    api_secret: '',
    testnet: settings?.testnet ?? true,
    enabled: settings?.enabled ?? false,
    position_size_usdt: settings?.position_size_usdt || 100,
    auto_trade: settings?.auto_trade ?? false,
  });
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState(null);

  const handleSave = async () => {
    await onSave({
      exchange,
      ...form,
      api_secret: form.api_secret || settings?.api_secret || '',
    });
  };

  const handleTest = async () => {
    setTesting(true);
    setTestResult(null);
    try {
      const result = await onTest(exchange);
      setTestResult(result);
    } catch (error) {
      setTestResult({ success: false, error: error.message });
    }
    setTesting(false);
  };

  return (
    <div className="exchange-settings">
      <h4>{exchange.toUpperCase()}</h4>
      
      <div className="form-group">
        <label>API Key</label>
        <input
          type="text"
          value={form.api_key}
          onChange={(e) => setForm({ ...form, api_key: e.target.value })}
          placeholder="Enter API Key"
        />
      </div>

      <div className="form-group">
        <label>API Secret</label>
        <input
          type="password"
          value={form.api_secret}
          onChange={(e) => setForm({ ...form, api_secret: e.target.value })}
          placeholder={settings?.api_secret ? '••••••••' : 'Enter API Secret'}
        />
      </div>

      <div className="form-row">
        <div className="form-group">
          <label>Position Size (USDT)</label>
          <input
            type="number"
            value={form.position_size_usdt}
            onChange={(e) => setForm({ ...form, position_size_usdt: parseFloat(e.target.value) })}
          />
        </div>
      </div>

      <div className="checkbox-row">
        <label className="checkbox-label">
          <input
            type="checkbox"
            checked={form.testnet}
            onChange={(e) => setForm({ ...form, testnet: e.target.checked })}
          />
          Testnet Mode
        </label>
        <label className="checkbox-label">
          <input
            type="checkbox"
            checked={form.enabled}
            onChange={(e) => setForm({ ...form, enabled: e.target.checked })}
          />
          Enabled
        </label>
        <label className="checkbox-label">
          <input
            type="checkbox"
            checked={form.auto_trade}
            onChange={(e) => setForm({ ...form, auto_trade: e.target.checked })}
          />
          Auto Trade
        </label>
      </div>

      {testResult && (
        <div className={`test-result ${testResult.success ? 'success' : 'error'}`}>
          {testResult.success ? (
            <>✓ Connected! Balances: {Object.entries(testResult.balances || {}).slice(0, 3).map(([k, v]) => `${k}: ${v}`).join(', ')}</>
          ) : (
            <>✗ {testResult.error}</>
          )}
        </div>
      )}

      <div className="button-row">
        <button className="btn btn-secondary" onClick={handleTest} disabled={testing}>
          {testing ? 'Testing...' : 'Test Connection'}
        </button>
        <button className="btn btn-primary" onClick={handleSave}>
          Save Settings
        </button>
      </div>
    </div>
  );
}

function SymbolChecker() {
  const [exchange, setExchange] = useState('binance');
  const [symbol, setSymbol] = useState('');
  const [timeframe, setTimeframe] = useState('1d');
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);

  const handleCheck = async () => {
    if (!symbol) return;
    setLoading(true);
    setResult(null);
    try {
      const data = await api('/api/signals/check', {
        method: 'POST',
        body: JSON.stringify({ exchange, symbol: symbol.toUpperCase(), timeframe }),
      });
      setResult(data);
    } catch (error) {
      setResult({ error: error.message });
    }
    setLoading(false);
  };

  return (
    <div className="symbol-checker">
      <div className="checker-form">
        <select value={exchange} onChange={(e) => setExchange(e.target.value)}>
          <option value="binance">Binance</option>
          <option value="mexc">MEXC</option>
        </select>
        <input
          type="text"
          placeholder="Symbol (e.g., BTCUSDT)"
          value={symbol}
          onChange={(e) => setSymbol(e.target.value.toUpperCase())}
          onKeyPress={(e) => e.key === 'Enter' && handleCheck()}
        />
        <select value={timeframe} onChange={(e) => setTimeframe(e.target.value)}>
          <option value="1m">1m</option>
          <option value="5m">5m</option>
          <option value="15m">15m</option>
          <option value="30m">30m</option>
          <option value="1h">1h</option>
          <option value="4h">4h</option>
          <option value="1d">1d</option>
          <option value="1w">1w</option>
        </select>
        <button className="btn btn-primary" onClick={handleCheck} disabled={loading}>
          {loading ? 'Checking...' : 'Check'}
        </button>
      </div>

      {result && (
        <div className="checker-result">
          {result.error ? (
            <div className="error">{result.error}</div>
          ) : (
            <div className="signal-info">
              <div className="info-row">
                <span className="label">Symbol:</span>
                <span className="value">{result.symbol}</span>
              </div>
              <div className="info-row">
                <span className="label">Signal:</span>
                <span className={`value signal-${result.signal_name?.toLowerCase()}`}>
                  {result.signal_name || 'NONE'}
                </span>
              </div>
              <div className="info-row">
                <span className="label">Close:</span>
                <span className="value">${result.close?.toFixed(6)}</span>
              </div>
              <div className="info-row">
                <span className="label">Upper Band:</span>
                <span className="value">${result.hband?.toFixed(6)}</span>
              </div>
              <div className="info-row">
                <span className="label">Filter:</span>
                <span className="value">${result.filter_value?.toFixed(6)}</span>
              </div>
              <div className="info-row">
                <span className="label">Lower Band:</span>
                <span className="value">${result.lband?.toFixed(6)}</span>
              </div>
              <div className="info-row">
                <span className="label">Position:</span>
                <span className="value">{result.position_status}</span>
              </div>
              <div className="info-row">
                <span className="label">Historical Triggers:</span>
                <span className="value">{result.total_historical_triggers}</span>
              </div>
              {result.is_first_trigger && (
                <div className="first-trigger-alert">
                  🎯 VIRGIN SIGNAL - First Ever Trigger!
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

// ============================================
// MAIN APP
// ============================================

export default function App() {
  const [activeTab, setActiveTab] = useState('dashboard');
  const [scannerRunning, setScannerRunning] = useState(false);
  const [wsConnected, setWsConnected] = useState(false);
  
  const [signals, setSignals] = useState([]);
  const [positions, setPositions] = useState([]);
  const [pnl, setPnl] = useState({ realized_pnl: 0, unrealized_pnl: 0, total_pnl: 0 });
  const [exchangeSettings, setExchangeSettings] = useState({});
  
  const [scannerConfig, setScannerConfig] = useState({
    exchanges: ['binance'],
    timeframes: ['1d'],
    quote_asset: 'USDT',
    scan_interval_seconds: 300,
    poles: 4,
    period: 144,
    multiplier: 1.414,
    reduced_lag: false,
    fast_response: false,
  });

  const handleWsMessage = useCallback((message) => {
    switch (message.type) {
      case 'init':
        setScannerRunning(message.data.scanner_running);
        setPositions(message.data.open_positions || []);
        setSignals(message.data.recent_signals || []);
        setPnl(message.data.pnl || { realized_pnl: 0, unrealized_pnl: 0, total_pnl: 0 });
        break;
      case 'signal':
        setSignals(prev => [message.data, ...prev.slice(0, 99)]);
        break;
      case 'position_update':
        setPositions(prev => {
          const idx = prev.findIndex(p => p.id === message.data.id);
          if (idx >= 0) {
            const updated = [...prev];
            updated[idx] = message.data;
            return updated;
          }
          return [message.data, ...prev];
        });
        break;
      case 'trade':
        // Could add trade notifications here
        break;
      default:
        break;
    }
  }, []);

  const { connected } = useWebSocket(handleWsMessage);

  useEffect(() => {
    setWsConnected(connected);
  }, [connected]);

  useEffect(() => {
    // Initial data load
    const loadData = async () => {
      try {
        const [signalsRes, positionsRes, pnlRes, settingsRes, statusRes] = await Promise.all([
          api('/api/signals?limit=50'),
          api('/api/positions/open'),
          api('/api/pnl/total'),
          api('/api/settings/exchanges'),
          api('/api/scanner/status'),
        ]);
        
        setSignals(signalsRes.signals || []);
        setPositions(positionsRes.positions || []);
        setPnl(pnlRes);
        setScannerRunning(statusRes.running);
        
        const settingsMap = {};
        for (const s of settingsRes.settings || []) {
          settingsMap[s.exchange] = s;
        }
        setExchangeSettings(settingsMap);
      } catch (error) {
        console.error('Failed to load initial data:', error);
      }
    };
    
    loadData();
  }, []);

  const handleStartScanner = async () => {
    try {
      await api('/api/scanner/start', {
        method: 'POST',
        body: JSON.stringify(scannerConfig),
      });
      setScannerRunning(true);
    } catch (error) {
      alert('Failed to start scanner: ' + error.message);
    }
  };

  const handleStopScanner = async () => {
    try {
      await api('/api/scanner/stop', { method: 'POST' });
      setScannerRunning(false);
    } catch (error) {
      alert('Failed to stop scanner: ' + error.message);
    }
  };

  const handleSaveExchangeSettings = async (settings) => {
    try {
      await api('/api/settings/exchanges', {
        method: 'POST',
        body: JSON.stringify(settings),
      });
      setExchangeSettings(prev => ({
        ...prev,
        [settings.exchange]: settings,
      }));
    } catch (error) {
      alert('Failed to save settings: ' + error.message);
    }
  };

  const handleTestExchange = async (exchange) => {
    return await api(`/api/settings/exchanges/${exchange}/test`, { method: 'POST' });
  };

  return (
    <div className="app">
      <header className="header">
        <div className="header-left">
          <h1>📊 Gaussian Channel Trader</h1>
          <div className="header-status">
            <StatusBadge active={wsConnected} label={wsConnected ? 'Connected' : 'Disconnected'} />
            <StatusBadge active={scannerRunning} label={scannerRunning ? 'Scanner Running' : 'Scanner Stopped'} />
          </div>
        </div>
        <nav className="nav">
          <button 
            className={`nav-btn ${activeTab === 'dashboard' ? 'active' : ''}`}
            onClick={() => setActiveTab('dashboard')}
          >
            Dashboard
          </button>
          <button 
            className={`nav-btn ${activeTab === 'signals' ? 'active' : ''}`}
            onClick={() => setActiveTab('signals')}
          >
            Signals
          </button>
          <button 
            className={`nav-btn ${activeTab === 'positions' ? 'active' : ''}`}
            onClick={() => setActiveTab('positions')}
          >
            Positions
          </button>
          <button 
            className={`nav-btn ${activeTab === 'settings' ? 'active' : ''}`}
            onClick={() => setActiveTab('settings')}
          >
            Settings
          </button>
        </nav>
      </header>

      <main className="main">
        {activeTab === 'dashboard' && (
          <div className="dashboard">
            <div className="dashboard-top">
              <Card title="Total PnL" className="pnl-summary">
                <PnLCard pnl={pnl} />
              </Card>
              
              <Card title="Quick Check" className="quick-check">
                <SymbolChecker />
              </Card>
            </div>

            <Card 
              title="Scanner Controls" 
              className="scanner-card"
              actions={
                <StatusBadge 
                  active={scannerRunning} 
                  label={scannerRunning ? 'Running' : 'Stopped'} 
                />
              }
            >
              <ScannerControls
                config={scannerConfig}
                setConfig={setScannerConfig}
                running={scannerRunning}
                onStart={handleStartScanner}
                onStop={handleStopScanner}
              />
            </Card>

            <div className="dashboard-grid">
              <Card title="Recent Signals" className="signals-card">
                <div className="table-container">
                  <table>
                    <thead>
                      <tr>
                        <th>Symbol</th>
                        <th>Exchange</th>
                        <th>TF</th>
                        <th>Signal</th>
                        <th>Price</th>
                        <th>Time</th>
                        <th>Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {signals.slice(0, 10).map((s, i) => (
                        <SignalRow key={s.id || i} signal={s} />
                      ))}
                      {signals.length === 0 && (
                        <tr><td colSpan="7" className="empty">No signals yet</td></tr>
                      )}
                    </tbody>
                  </table>
                </div>
              </Card>

              <Card title="Open Positions" className="positions-card">
                <div className="table-container">
                  <table>
                    <thead>
                      <tr>
                        <th>Symbol</th>
                        <th>Exchange</th>
                        <th>TF</th>
                        <th>Qty</th>
                        <th>Entry</th>
                        <th>Current</th>
                        <th>PnL</th>
                      </tr>
                    </thead>
                    <tbody>
                      {positions.map((p, i) => (
                        <PositionRow key={p.id || i} position={p} />
                      ))}
                      {positions.length === 0 && (
                        <tr><td colSpan="7" className="empty">No open positions</td></tr>
                      )}
                    </tbody>
                  </table>
                </div>
              </Card>
            </div>
          </div>
        )}

        {activeTab === 'signals' && (
          <Card title="All Signals">
            <div className="table-container full">
              <table>
                <thead>
                  <tr>
                    <th>Symbol</th>
                    <th>Exchange</th>
                    <th>Timeframe</th>
                    <th>Signal</th>
                    <th>Price</th>
                    <th>Time</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {signals.map((s, i) => (
                    <SignalRow key={s.id || i} signal={s} />
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        )}

        {activeTab === 'positions' && (
          <Card title="All Positions">
            <div className="table-container full">
              <table>
                <thead>
                  <tr>
                    <th>Symbol</th>
                    <th>Exchange</th>
                    <th>Timeframe</th>
                    <th>Quantity</th>
                    <th>Entry Price</th>
                    <th>Current Price</th>
                    <th>Unrealized PnL</th>
                  </tr>
                </thead>
                <tbody>
                  {positions.map((p, i) => (
                    <PositionRow key={p.id || i} position={p} />
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        )}

        {activeTab === 'settings' && (
          <div className="settings-page">
            <Card title="Exchange API Settings">
              <div className="exchange-settings-grid">
                <ExchangeSettings
                  exchange="binance"
                  settings={exchangeSettings.binance}
                  onSave={handleSaveExchangeSettings}
                  onTest={handleTestExchange}
                />
                <ExchangeSettings
                  exchange="mexc"
                  settings={exchangeSettings.mexc}
                  onSave={handleSaveExchangeSettings}
                  onTest={handleTestExchange}
                />
              </div>
            </Card>
          </div>
        )}
      </main>
    </div>
  );
}
