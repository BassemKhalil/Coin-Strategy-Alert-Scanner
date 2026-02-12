import React, { useState, useEffect, useCallback, useRef } from 'react';

// ============================================
// CONFIGURATION
// ============================================

const API_BASE = 'http://localhost:8000';
const WS_URL = 'ws://localhost:8000/ws';

const EXCHANGES = [
  { id: 'binance', name: 'Binance' },
  { id: 'mexc', name: 'MEXC' },
  { id: 'bybit', name: 'ByBit' },
  { id: 'coinbase', name: 'Coinbase' },
  { id: 'hyperliquid', name: 'HyperLiquid' },
];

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
      };
      
      ws.onmessage = (event) => {
        const data = JSON.parse(event.data);
        onMessage(data);
      };
      
      ws.onclose = () => {
        setConnected(false);
        setTimeout(connect, 3000);
      };
      
      wsRef.current = ws;
    };

    connect();
    return () => wsRef.current?.close();
  }, [onMessage]);

  return { connected };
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

function Tabs({ tabs, activeTab, onChange }) {
  return (
    <div className="tabs">
      {tabs.map(tab => (
        <button key={tab.id} className={`tab ${activeTab === tab.id ? 'active' : ''}`} onClick={() => onChange(tab.id)}>
          {tab.label}
          {tab.count !== undefined && <span className="tab-count">{tab.count}</span>}
        </button>
      ))}
    </div>
  );
}

function SignalRow({ signal }) {
  const isEntry = signal.signal_type === 'LONG_ENTRY';
  const isVirgin = signal.is_first_trigger || signal.signal_category === 'VIRGIN';
  
  return (
    <tr className={`${isEntry ? 'signal-entry' : 'signal-exit'} ${isVirgin ? 'virgin-signal' : ''}`}>
      <td>
        <span className="symbol">{signal.symbol}</span>
        {isVirgin && <span className="virgin-badge">VIRGIN</span>}
      </td>
      <td><span className="exchange-badge">{signal.exchange}</span></td>
      <td>{signal.timeframe}</td>
      <td><span className={`signal-type ${isEntry ? 'buy' : 'sell'}`}>{isEntry ? '▲ LONG' : '▼ EXIT'}</span></td>
      <td className="price">${signal.price?.toFixed(6)}</td>
      <td className="timestamp">{new Date(signal.timestamp).toLocaleString()}</td>
      <td><StatusBadge active={signal.executed} label={signal.executed ? 'Executed' : 'Pending'} /></td>
    </tr>
  );
}

function PositionRow({ position }) {
  const pnlClass = position.unrealized_pnl >= 0 ? 'profit' : 'loss';
  return (
    <tr>
      <td><span className="symbol">{position.symbol}</span></td>
      <td><span className="exchange-badge">{position.exchange}</span></td>
      <td>{position.timeframe}</td>
      <td className="quantity">{position.quantity?.toFixed(6)}</td>
      <td className="price">${position.entry_price?.toFixed(6)}</td>
      <td className="price">${position.current_price?.toFixed(6)}</td>
      <td className={`pnl ${pnlClass}`}>
        ${position.unrealized_pnl?.toFixed(2)}
        <span className="pnl-pct">({position.unrealized_pnl_pct?.toFixed(2)}%)</span>
      </td>
    </tr>
  );
}

function NewListingRow({ listing }) {
  const changeClass = (listing.price_change_pct || 0) >= 0 ? 'profit' : 'loss';
  return (
    <tr>
      <td><span className="symbol">{listing.symbol}</span></td>
      <td><span className="exchange-badge">{listing.exchange}</span></td>
      <td>{listing.days_since_listing}d ago</td>
      <td className="price">${listing.first_price?.toFixed(6) || '-'}</td>
      <td className="price">${listing.current_price?.toFixed(6) || '-'}</td>
      <td className={`pnl ${changeClass}`}>
        {listing.price_change_pct ? `${listing.price_change_pct >= 0 ? '+' : ''}${listing.price_change_pct.toFixed(1)}%` : '-'}
      </td>
    </tr>
  );
}

function LiveCountdown({ targetDate }) {
  const [countdown, setCountdown] = useState({ text: '', hours: 0, seconds: 0 });

  useEffect(() => {
    const update = () => {
      const now = new Date();
      const target = new Date(targetDate);
      const diff = target - now;

      if (diff <= 0) {
        setCountdown({ text: 'Listed', hours: 0, seconds: 0 });
        return;
      }

      const totalSeconds = Math.floor(diff / 1000);
      const days = Math.floor(totalSeconds / 86400);
      const hours = Math.floor((totalSeconds % 86400) / 3600);
      const minutes = Math.floor((totalSeconds % 3600) / 60);
      const secs = totalSeconds % 60;
      const totalHours = diff / 3600000;

      let text;
      if (days > 0) {
        text = `${days}d ${hours}h ${minutes}m ${secs}s`;
      } else if (hours > 0) {
        text = `${hours}h ${minutes}m ${secs}s`;
      } else if (minutes > 0) {
        text = `${minutes}m ${secs}s`;
      } else {
        text = `${secs}s`;
      }

      setCountdown({ text, hours: totalHours, seconds: totalSeconds });
    };

    update();
    const interval = setInterval(update, 1000);
    return () => clearInterval(interval);
  }, [targetDate]);

  return (
    <span className={`countdown-badge ${countdown.hours < 24 ? 'urgent' : ''} ${countdown.hours < 1 ? 'imminent' : ''}`}>
      {countdown.text}
    </span>
  );
}

function UpcomingListingRow({ listing, onDelete }) {
  const hoursLeft = (() => {
    const diff = new Date(listing.listing_date) - new Date();
    return diff > 0 ? diff / 3600000 : 0;
  })();

  return (
    <tr className={hoursLeft < 24 ? 'listing-soon' : ''}>
      <td><span className="symbol">{listing.symbol}</span></td>
      <td><span className="exchange-badge">{listing.exchange}</span></td>
      <td className="countdown">
        <LiveCountdown targetDate={listing.listing_date} />
      </td>
      <td>{new Date(listing.listing_date).toLocaleString()}</td>
      <td>
        {listing.source && listing.source !== 'manual' && <span className="source-badge">{listing.source}</span>}
        {listing.announcement_url && <a href={listing.announcement_url} target="_blank" rel="noopener noreferrer" className="link">Link ↗</a>}
      </td>
      <td>
        {(!listing.source || listing.source === 'manual') && (
          <button className="btn-icon" onClick={() => onDelete(listing.id)} title="Delete">✕</button>
        )}
      </td>
    </tr>
  );
}

function PnLCard({ pnl }) {
  return (
    <div className="pnl-card">
      <div className="pnl-row">
        <div className="pnl-item">
          <span className="pnl-label">Realized</span>
          <span className={`pnl-value ${pnl.realized_pnl >= 0 ? 'profit' : 'loss'}`}>${pnl.realized_pnl?.toFixed(2)}</span>
        </div>
        <div className="pnl-item">
          <span className="pnl-label">Unrealized</span>
          <span className={`pnl-value ${pnl.unrealized_pnl >= 0 ? 'profit' : 'loss'}`}>${pnl.unrealized_pnl?.toFixed(2)}</span>
        </div>
        <div className="pnl-item total">
          <span className="pnl-label">Total</span>
          <span className={`pnl-value ${pnl.total_pnl >= 0 ? 'profit' : 'loss'}`}>${pnl.total_pnl?.toFixed(2)}</span>
        </div>
      </div>
    </div>
  );
}

function ScannerControls({ config, setConfig, running, onStart, onStop }) {
  const timeframes = ['1m', '5m', '15m', '30m', '1h', '4h', '1d', '1w'];

  return (
    <div className="scanner-controls">
      <div className="control-group">
        <label>Exchanges</label>
        <div className="checkbox-group">
          {EXCHANGES.map(ex => (
            <label key={ex.id} className="checkbox-label">
              <input type="checkbox" checked={config.exchanges.includes(ex.id)}
                onChange={(e) => setConfig({ ...config, exchanges: e.target.checked 
                  ? [...config.exchanges, ex.id] 
                  : config.exchanges.filter(x => x !== ex.id) })}
                disabled={running} />
              {ex.name}
            </label>
          ))}
        </div>
      </div>

      <div className="control-group">
        <label>Timeframes</label>
        <div className="checkbox-group">
          {timeframes.map(tf => (
            <label key={tf} className="checkbox-label">
              <input type="checkbox" checked={config.timeframes.includes(tf)}
                onChange={(e) => setConfig({ ...config, timeframes: e.target.checked 
                  ? [...config.timeframes, tf] 
                  : config.timeframes.filter(x => x !== tf) })}
                disabled={running} />
              {tf}
            </label>
          ))}
        </div>
      </div>

      <div className="control-row">
        <div className="control-group">
          <label>Scan Interval (sec)</label>
          <input type="number" value={config.scan_interval_seconds}
            onChange={(e) => setConfig({ ...config, scan_interval_seconds: parseInt(e.target.value) })}
            disabled={running} min={30} />
        </div>
        <div className="control-group">
          <label>Poles</label>
          <input type="number" value={config.poles}
            onChange={(e) => setConfig({ ...config, poles: parseInt(e.target.value) })}
            disabled={running} min={1} max={9} />
        </div>
        <div className="control-group">
          <label>Period</label>
          <input type="number" value={config.period}
            onChange={(e) => setConfig({ ...config, period: parseInt(e.target.value) })}
            disabled={running} min={2} />
        </div>
        <div className="control-group">
          <label>Multiplier</label>
          <input type="number" step="0.001" value={config.multiplier}
            onChange={(e) => setConfig({ ...config, multiplier: parseFloat(e.target.value) })}
            disabled={running} />
        </div>
      </div>

      <div className="scanner-actions">
        {!running ? (
          <button className="btn btn-primary" onClick={onStart}>▶ Start Scanner</button>
        ) : (
          <button className="btn btn-danger" onClick={onStop}>■ Stop Scanner</button>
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

  const handleTest = async () => {
    setTesting(true);
    setTestResult(null);
    try {
      const result = await onTest(exchange.id);
      setTestResult(result);
    } catch (error) {
      setTestResult({ success: false, error: error.message });
    }
    setTesting(false);
  };

  return (
    <div className="exchange-settings">
      <h4>{exchange.name}</h4>
      <div className="form-group">
        <label>API Key</label>
        <input type="text" value={form.api_key}
          onChange={(e) => setForm({ ...form, api_key: e.target.value })} placeholder="Enter API Key" />
      </div>
      <div className="form-group">
        <label>API Secret</label>
        <input type="password" value={form.api_secret}
          onChange={(e) => setForm({ ...form, api_secret: e.target.value })}
          placeholder={settings?.api_secret ? '••••••••' : 'Enter API Secret'} />
      </div>
      <div className="form-row">
        <div className="form-group">
          <label>Position Size (USDT)</label>
          <input type="number" value={form.position_size_usdt}
            onChange={(e) => setForm({ ...form, position_size_usdt: parseFloat(e.target.value) })} />
        </div>
      </div>
      <div className="checkbox-row">
        <label className="checkbox-label">
          <input type="checkbox" checked={form.testnet}
            onChange={(e) => setForm({ ...form, testnet: e.target.checked })} />Testnet
        </label>
        <label className="checkbox-label">
          <input type="checkbox" checked={form.enabled}
            onChange={(e) => setForm({ ...form, enabled: e.target.checked })} />Enabled
        </label>
        <label className="checkbox-label">
          <input type="checkbox" checked={form.auto_trade}
            onChange={(e) => setForm({ ...form, auto_trade: e.target.checked })} />Auto Trade
        </label>
      </div>
      {testResult && (
        <div className={`test-result ${testResult.success ? 'success' : 'error'}`}>
          {testResult.success ? '✓ Connected!' : `✗ ${testResult.error}`}
        </div>
      )}
      <div className="button-row">
        <button className="btn btn-secondary" onClick={handleTest} disabled={testing}>
          {testing ? 'Testing...' : 'Test'}
        </button>
        <button className="btn btn-primary" onClick={() => onSave({
          exchange: exchange.id, ...form,
          api_secret: form.api_secret || settings?.api_secret || '',
        })}>Save</button>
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
          {EXCHANGES.map(ex => <option key={ex.id} value={ex.id}>{ex.name}</option>)}
        </select>
        <input type="text" placeholder="Symbol (e.g., BTCUSDT)" value={symbol}
          onChange={(e) => setSymbol(e.target.value.toUpperCase())}
          onKeyPress={(e) => e.key === 'Enter' && handleCheck()} />
        <select value={timeframe} onChange={(e) => setTimeframe(e.target.value)}>
          {['1m', '5m', '15m', '30m', '1h', '4h', '1d', '1w'].map(tf => <option key={tf} value={tf}>{tf}</option>)}
        </select>
        <button className="btn btn-primary" onClick={handleCheck} disabled={loading}>
          {loading ? '...' : 'Check'}
        </button>
      </div>
      {result && (
        <div className="checker-result">
          {result.error ? (
            <div className="error">{result.error}</div>
          ) : (
            <div className="signal-info">
              <div className="info-grid">
                <div className="info-item"><span className="label">Signal</span>
                  <span className={`value signal-${result.signal_name?.toLowerCase()}`}>{result.signal_name || 'NONE'}</span>
                </div>
                <div className="info-item"><span className="label">Close</span><span className="value">${result.close?.toFixed(6)}</span></div>
                <div className="info-item"><span className="label">Upper Band</span><span className="value">${result.hband?.toFixed(6)}</span></div>
                <div className="info-item"><span className="label">Position</span><span className="value">{result.position_status}</span></div>
              </div>
              {result.is_first_trigger && <div className="first-trigger-alert">🎯 VIRGIN SIGNAL - First Ever Trigger!</div>}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function AddUpcomingListingForm({ onAdd }) {
  const [form, setForm] = useState({ symbol: '', exchange: 'binance', listing_date: '', announcement_url: '', notes: '' });
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!form.symbol || !form.listing_date) return;
    setSubmitting(true);
    try {
      await onAdd({
        ...form,
        symbol: form.symbol.toUpperCase(),
        base_asset: form.symbol.toUpperCase(),
        trading_pairs: `${form.symbol.toUpperCase()}USDT`,
      });
      setForm({ symbol: '', exchange: 'binance', listing_date: '', announcement_url: '', notes: '' });
    } catch (error) {
      alert('Failed to add listing: ' + error.message);
    }
    setSubmitting(false);
  };

  return (
    <form className="add-listing-form" onSubmit={handleSubmit}>
      <div className="form-row">
        <input type="text" placeholder="Symbol (e.g., BTC)" value={form.symbol}
          onChange={(e) => setForm({ ...form, symbol: e.target.value.toUpperCase() })} required />
        <select value={form.exchange} onChange={(e) => setForm({ ...form, exchange: e.target.value })}>
          {EXCHANGES.map(ex => <option key={ex.id} value={ex.id}>{ex.name}</option>)}
        </select>
        <input type="datetime-local" value={form.listing_date}
          onChange={(e) => setForm({ ...form, listing_date: e.target.value })} required />
      </div>
      <div className="form-row">
        <input type="url" placeholder="Announcement URL (optional)" value={form.announcement_url}
          onChange={(e) => setForm({ ...form, announcement_url: e.target.value })} style={{ flex: 2 }} />
        <button type="submit" className="btn btn-primary" disabled={submitting}>
          {submitting ? 'Adding...' : '+ Add Listing'}
        </button>
      </div>
    </form>
  );
}

// ============================================
// MAIN APP
// ============================================

export default function App() {
  const [activeTab, setActiveTab] = useState('dashboard');
  const [signalTab, setSignalTab] = useState('all');
  const [scannerRunning, setScannerRunning] = useState(false);
  const [wsConnected, setWsConnected] = useState(false);
  
  const [signals, setSignals] = useState([]);
  const [virginSignals, setVirginSignals] = useState([]);
  const [positions, setPositions] = useState([]);
  const [pnl, setPnl] = useState({ realized_pnl: 0, unrealized_pnl: 0, total_pnl: 0 });
  const [exchangeSettings, setExchangeSettings] = useState({});
  
  const [newListings, setNewListings] = useState([]);
  const [upcomingListings, setUpcomingListings] = useState([]);
  const [loadingListings, setLoadingListings] = useState(false);
  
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
        setVirginSignals(message.data.virgin_signals || []);
        setPnl(message.data.pnl || { realized_pnl: 0, unrealized_pnl: 0, total_pnl: 0 });
        setUpcomingListings(message.data.upcoming_listings || []);
        break;
      case 'signal':
        setSignals(prev => [message.data, ...prev.slice(0, 99)]);
        if (message.data.is_first_trigger || message.data.signal_category === 'VIRGIN') {
          setVirginSignals(prev => [message.data, ...prev.slice(0, 49)]);
        }
        break;
      case 'position_update':
        setPositions(prev => {
          const idx = prev.findIndex(p => p.id === message.data.id);
          if (idx >= 0) { const updated = [...prev]; updated[idx] = message.data; return updated; }
          return [message.data, ...prev];
        });
        break;
      default: break;
    }
  }, []);

  const { connected } = useWebSocket(handleWsMessage);
  useEffect(() => { setWsConnected(connected); }, [connected]);
  useEffect(() => { loadInitialData(); }, []);

  const loadInitialData = async () => {
    try {
      const [signalsRes, virginRes, positionsRes, pnlRes, settingsRes, statusRes] = await Promise.all([
        api('/api/signals?limit=50'), api('/api/signals/virgin?limit=20'),
        api('/api/positions/open'), api('/api/pnl/total'),
        api('/api/settings/exchanges'), api('/api/scanner/status'),
      ]);
      setSignals(signalsRes.signals || []);
      setVirginSignals(virginRes.signals || []);
      setPositions(positionsRes.positions || []);
      setPnl(pnlRes);
      setScannerRunning(statusRes.running);
      const settingsMap = {};
      for (const s of settingsRes.settings || []) settingsMap[s.exchange] = s;
      setExchangeSettings(settingsMap);
    } catch (error) { console.error('Failed to load data:', error); }
  };

  const loadListings = async () => {
    setLoadingListings(true);
    try {
      const [newRes, upcomingRes] = await Promise.all([
        api('/api/listings/new?max_days=30'), api('/api/listings/upcoming'),
      ]);
      setNewListings(newRes.listings || []);
      setUpcomingListings(upcomingRes.listings || []);
    } catch (error) { console.error('Failed to load listings:', error); }
    setLoadingListings(false);
  };

  const handleStartScanner = async () => {
    try {
      await api('/api/scanner/start', { method: 'POST', body: JSON.stringify(scannerConfig) });
      setScannerRunning(true);
    } catch (error) { alert('Failed to start scanner: ' + error.message); }
  };

  const handleStopScanner = async () => {
    try {
      await api('/api/scanner/stop', { method: 'POST' });
      setScannerRunning(false);
    } catch (error) { alert('Failed to stop scanner: ' + error.message); }
  };

  const handleSaveExchangeSettings = async (settings) => {
    try {
      await api('/api/settings/exchanges', { method: 'POST', body: JSON.stringify(settings) });
      setExchangeSettings(prev => ({ ...prev, [settings.exchange]: settings }));
    } catch (error) { alert('Failed to save settings: ' + error.message); }
  };

  const handleTestExchange = async (exchange) => await api(`/api/settings/exchanges/${exchange}/test`, { method: 'POST' });

  const handleAddUpcomingListing = async (listing) => {
    await api('/api/listings/upcoming', { method: 'POST', body: JSON.stringify(listing) });
    loadListings();
  };

  const handleDeleteUpcomingListing = async (id) => {
    await api(`/api/listings/upcoming/${id}`, { method: 'DELETE' });
    setUpcomingListings(prev => prev.filter(l => l.id !== id));
  };

  const displayedSignals = signalTab === 'virgin' ? virginSignals : signals;

  return (
    <div className="app">
      <header className="header">
        <div className="header-left">
          <h1>📊 Gaussian Channel Trader</h1>
          <div className="header-status">
            <StatusBadge active={wsConnected} label={wsConnected ? 'Live' : 'Offline'} />
            <StatusBadge active={scannerRunning} label={scannerRunning ? 'Scanning' : 'Stopped'} />
          </div>
        </div>
        <nav className="nav">
          {[
            { id: 'dashboard', label: 'Dashboard' },
            { id: 'signals', label: 'Signal Scanner' },
            { id: 'listings', label: 'Listings' },
            { id: 'positions', label: 'Positions' },
            { id: 'settings', label: 'Settings' },
          ].map(tab => (
            <button key={tab.id} className={`nav-btn ${activeTab === tab.id ? 'active' : ''}`}
              onClick={() => { setActiveTab(tab.id); if (tab.id === 'listings') loadListings(); }}>
              {tab.label}
            </button>
          ))}
        </nav>
      </header>

      <main className="main">
        {activeTab === 'dashboard' && (
          <div className="dashboard">
            <div className="dashboard-top">
              <Card title="Total PnL" className="pnl-summary"><PnLCard pnl={pnl} /></Card>
              <Card title="Quick Check" className="quick-check"><SymbolChecker /></Card>
            </div>
            <div className="dashboard-grid">
              <Card title="Recent Signals" className="signals-card"
                actions={<Tabs tabs={[
                  { id: 'all', label: 'All', count: signals.length },
                  { id: 'virgin', label: 'Virgin', count: virginSignals.length },
                ]} activeTab={signalTab} onChange={setSignalTab} />}>
                <div className="table-container">
                  <table><thead><tr><th>Symbol</th><th>Exchange</th><th>TF</th><th>Signal</th><th>Price</th><th>Time</th><th>Status</th></tr></thead>
                    <tbody>
                      {displayedSignals.slice(0, 10).map((s, i) => <SignalRow key={s.id || i} signal={s} />)}
                      {displayedSignals.length === 0 && <tr><td colSpan="7" className="empty">No signals yet</td></tr>}
                    </tbody>
                  </table>
                </div>
              </Card>
              <Card title="Open Positions" className="positions-card">
                <div className="table-container">
                  <table><thead><tr><th>Symbol</th><th>Exchange</th><th>TF</th><th>Qty</th><th>Entry</th><th>Current</th><th>PnL</th></tr></thead>
                    <tbody>
                      {positions.map((p, i) => <PositionRow key={p.id || i} position={p} />)}
                      {positions.length === 0 && <tr><td colSpan="7" className="empty">No open positions</td></tr>}
                    </tbody>
                  </table>
                </div>
              </Card>
            </div>
          </div>
        )}

        {activeTab === 'signals' && (
          <div className="signal-scanner-page">
            <Card title="Scanner Controls" className="scanner-card"
              actions={<StatusBadge active={scannerRunning} label={scannerRunning ? 'Running' : 'Stopped'} />}>
              <ScannerControls config={scannerConfig} setConfig={setScannerConfig} running={scannerRunning}
                onStart={handleStartScanner} onStop={handleStopScanner} />
            </Card>
            <Card title="All Signals" actions={<Tabs tabs={[
              { id: 'all', label: 'All Buy Signals', count: signals.length },
              { id: 'virgin', label: 'Virgin Signals Only', count: virginSignals.length },
            ]} activeTab={signalTab} onChange={setSignalTab} />}>
              <div className="table-container full">
                <table><thead><tr><th>Symbol</th><th>Exchange</th><th>Timeframe</th><th>Signal</th><th>Price</th><th>Time</th><th>Status</th></tr></thead>
                  <tbody>{displayedSignals.map((s, i) => <SignalRow key={s.id || i} signal={s} />)}</tbody>
                </table>
              </div>
            </Card>
          </div>
        )}

        {activeTab === 'listings' && (
          <div className="listings-page">
            <Card title="Upcoming Listings" className="upcoming-card"
              actions={<button className="btn btn-secondary" onClick={loadListings} disabled={loadingListings}>
                {loadingListings ? 'Loading...' : '↻ Refresh'}
              </button>}>
              <AddUpcomingListingForm onAdd={handleAddUpcomingListing} />
              <div className="table-container">
                <table><thead><tr><th>Symbol</th><th>Exchange</th><th>Countdown</th><th>Listing Date</th><th>Source</th><th></th></tr></thead>
                  <tbody>
                    {upcomingListings.map((l, i) => <UpcomingListingRow key={l.id || `${l.symbol}-${l.exchange}-${i}`} listing={l} onDelete={handleDeleteUpcomingListing} />)}
                    {upcomingListings.length === 0 && <tr><td colSpan="6" className="empty">{loadingListings ? 'Fetching from exchanges...' : 'No upcoming listings'}</td></tr>}
                  </tbody>
                </table>
              </div>
            </Card>
            <Card title="Recently Listed (Last 30 Days)" className="new-listings-card">
              <div className="table-container">
                <table><thead><tr><th>Symbol</th><th>Exchange</th><th>Listed</th><th>First Price</th><th>Current</th><th>Change</th></tr></thead>
                  <tbody>
                    {newListings.slice(0, 20).map((l, i) => <NewListingRow key={`${l.symbol}-${l.exchange}-${i}`} listing={l} />)}
                    {newListings.length === 0 && <tr><td colSpan="6" className="empty">{loadingListings ? 'Loading...' : 'No new listings'}</td></tr>}
                  </tbody>
                </table>
              </div>
            </Card>
          </div>
        )}

        {activeTab === 'positions' && (
          <Card title="All Positions">
            <div className="table-container full">
              <table><thead><tr><th>Symbol</th><th>Exchange</th><th>Timeframe</th><th>Quantity</th><th>Entry</th><th>Current</th><th>PnL</th></tr></thead>
                <tbody>{positions.map((p, i) => <PositionRow key={p.id || i} position={p} />)}</tbody>
              </table>
            </div>
          </Card>
        )}

        {activeTab === 'settings' && (
          <div className="settings-page">
            <Card title="Exchange API Settings">
              <div className="exchange-settings-grid">
                {EXCHANGES.map(ex => <ExchangeSettings key={ex.id} exchange={ex} settings={exchangeSettings[ex.id]}
                  onSave={handleSaveExchangeSettings} onTest={handleTestExchange} />)}
              </div>
            </Card>
          </div>
        )}
      </main>
    </div>
  );
}
