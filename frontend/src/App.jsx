import React, { useState, useEffect, useCallback } from 'react';
import { useWebSocket } from './hooks/useWebSocket';
import { api } from './hooks/useApi';
import { StatusBadge, ErrorMessage } from './components/Common';
import { Dashboard } from './pages/Dashboard';
import { SignalsPage } from './pages/SignalsPage';
import { ListingsPage } from './pages/ListingsPage';
import { PositionsPage } from './pages/PositionsPage';
import { SettingsPage } from './pages/SettingsPage';

const MAX_LOGS = 100;

export default function App() {
  const [activeTab, setActiveTab] = useState('dashboard');
  const [signalTab, setSignalTab] = useState('all');
  const [scannerRunning, setScannerRunning] = useState(false);
  const [wsConnected, setWsConnected] = useState(false);
  const [globalError, setGlobalError] = useState(null);

  const [signals, setSignals] = useState([]);
  const [virginSignals, setVirginSignals] = useState([]);
  const [positions, setPositions] = useState([]);
  const [pnl, setPnl] = useState({ realized_pnl: 0, unrealized_pnl: 0, total_pnl: 0 });
  const [exchangeSettings, setExchangeSettings] = useState({});
  const [strategies, setStrategies] = useState([]);
  const [scannerLogs, setScannerLogs] = useState([]);

  const [newListings, setNewListings] = useState([]);
  const [upcomingListings, setUpcomingListings] = useState([]);
  const [loadingListings, setLoadingListings] = useState(false);

  const [scannerConfig, setScannerConfig] = useState({
    exchanges: ['binance'],
    timeframes: ['1d'],
    quote_asset: 'USDT',
    scan_interval_seconds: 300,
    strategy_name: 'gaussian_channel',
    strategy_params: { poles: 4, period: 144, multiplier: 1.414, reduced_lag: false, fast_response: false },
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
        if (message.data.strategies) setStrategies(message.data.strategies);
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
      case 'scanner_log':
        setScannerLogs(prev => [...prev.slice(-(MAX_LOGS - 1)), message.data]);
        break;
      default: break;
    }
  }, []);

  const { connected } = useWebSocket(handleWsMessage);
  useEffect(() => { setWsConnected(connected); }, [connected]);
  useEffect(() => { loadInitialData(); }, []);

  const loadInitialData = async () => {
    try {
      const [signalsRes, virginRes, positionsRes, pnlRes, settingsRes, statusRes, stratRes] = await Promise.all([
        api('/api/signals?limit=50'), api('/api/signals/virgin?limit=20'),
        api('/api/positions/open'), api('/api/pnl/total'),
        api('/api/settings/exchanges'), api('/api/scanner/status'),
        api('/api/strategies'),
      ]);
      setSignals(signalsRes.signals || []);
      setVirginSignals(virginRes.signals || []);
      setPositions(positionsRes.positions || []);
      setPnl(pnlRes);
      setScannerRunning(statusRes.running);
      setStrategies(stratRes.strategies || []);

      const settingsMap = {};
      for (const s of settingsRes.settings || []) settingsMap[s.exchange] = s;
      setExchangeSettings(settingsMap);
    } catch (error) {
      setGlobalError('Failed to connect to the backend. Make sure the server is running on port 8000.');
    }
  };

  const loadListings = async () => {
    setLoadingListings(true);
    try {
      const [newRes, upcomingRes] = await Promise.all([
        api('/api/listings/new?max_days=30'), api('/api/listings/upcoming'),
      ]);
      setNewListings(newRes.listings || []);
      setUpcomingListings(upcomingRes.listings || []);
    } catch (error) {
      setGlobalError('Failed to load listings: ' + error.message);
    }
    setLoadingListings(false);
  };

  const handleStartScanner = async () => {
    try {
      setScannerLogs([]);
      await api('/api/scanner/start', { method: 'POST', body: JSON.stringify(scannerConfig) });
      setScannerRunning(true);
      setGlobalError(null);
    } catch (error) { setGlobalError(error.message); }
  };

  const handleStopScanner = async () => {
    try {
      await api('/api/scanner/stop', { method: 'POST' });
      setScannerRunning(false);
    } catch (error) { setGlobalError(error.message); }
  };

  const handleClearSignals = async () => {
    try {
      await api('/api/signals', { method: 'DELETE' });
      setSignals([]);
      setVirginSignals([]);
    } catch (error) { setGlobalError(error.message); }
  };

  const handleDeleteSignal = async (signalId) => {
    try {
      await api(`/api/signals/${signalId}`, { method: 'DELETE' });
      setSignals(prev => prev.filter(s => s.id !== signalId));
      setVirginSignals(prev => prev.filter(s => s.id !== signalId));
    } catch (error) { setGlobalError(error.message); }
  };

  const handleSaveExchangeSettings = async (settings) => {
    try {
      await api('/api/settings/exchanges', { method: 'POST', body: JSON.stringify(settings) });
      setExchangeSettings(prev => ({ ...prev, [settings.exchange]: settings }));
      setGlobalError(null);
    } catch (error) { setGlobalError(error.message); }
  };

  const handleTestExchange = async (exchange) => {
    try {
      return await api(`/api/settings/exchanges/${exchange}/test`, { method: 'POST' });
    } catch (error) {
      return { success: false, error: error.message };
    }
  };

  const handleAddUpcomingListing = async (listing) => {
    await api('/api/listings/upcoming', { method: 'POST', body: JSON.stringify(listing) });
    loadListings();
  };

  const handleDeleteUpcomingListing = async (id) => {
    await api(`/api/listings/upcoming/${id}`, { method: 'DELETE' });
    setUpcomingListings(prev => prev.filter(l => l.id !== id));
  };

  return (
    <div className="app">
      <header className="header">
        <div className="header-left">
          <h1>Portfolio Tools</h1>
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
        <ErrorMessage error={globalError} onDismiss={() => setGlobalError(null)} />

        {activeTab === 'dashboard' && (
          <Dashboard
            pnl={pnl} signals={signals} virginSignals={virginSignals} positions={positions}
            signalTab={signalTab} setSignalTab={setSignalTab}
            strategies={strategies}
            onClearSignals={handleClearSignals} onDeleteSignal={handleDeleteSignal}
          />
        )}

        {activeTab === 'signals' && (
          <SignalsPage
            signals={signals} virginSignals={virginSignals}
            signalTab={signalTab} setSignalTab={setSignalTab}
            onClearSignals={handleClearSignals} onDeleteSignal={handleDeleteSignal}
            scannerRunning={scannerRunning} scannerConfig={scannerConfig} setScannerConfig={setScannerConfig}
            onStartScanner={handleStartScanner} onStopScanner={handleStopScanner}
            strategies={strategies} scannerLogs={scannerLogs}
          />
        )}

        {activeTab === 'listings' && (
          <ListingsPage
            newListings={newListings} upcomingListings={upcomingListings}
            loadingListings={loadingListings} onLoadListings={loadListings}
            onAddUpcomingListing={handleAddUpcomingListing}
            onDeleteUpcomingListing={handleDeleteUpcomingListing}
          />
        )}

        {activeTab === 'positions' && <PositionsPage positions={positions} />}

        {activeTab === 'settings' && (
          <SettingsPage
            exchangeSettings={exchangeSettings}
            onSaveSettings={handleSaveExchangeSettings}
            onTestExchange={handleTestExchange}
          />
        )}
      </main>
    </div>
  );
}
