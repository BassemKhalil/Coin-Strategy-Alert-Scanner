import React, { useState } from 'react';
import { EXCHANGES, TIMEFRAMES } from '../config';
import { api } from '../hooks/useApi';

export function SymbolChecker({ strategies = [] }) {
  const [exchange, setExchange] = useState('binance');
  const [symbol, setSymbol] = useState('');
  const [timeframe, setTimeframe] = useState('1d');
  const [strategyName, setStrategyName] = useState('gaussian_channel');
  const [onEveryTick, setOnEveryTick] = useState(false);
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);

  const handleCheck = async () => {
    if (!symbol) return;
    setLoading(true);
    setResult(null);
    try {
      const data = await api('/api/signals/check', {
        method: 'POST',
        body: JSON.stringify({
          exchange,
          symbol: symbol.toUpperCase(),
          timeframe,
          strategy_name: strategyName,
          strategy_params: {},
          on_every_tick: onEveryTick,
        }),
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
        <input
          type="text"
          placeholder="Symbol (e.g., BTCUSDT)"
          value={symbol}
          onChange={(e) => setSymbol(e.target.value.toUpperCase())}
          onKeyPress={(e) => e.key === 'Enter' && handleCheck()}
        />
        <select value={timeframe} onChange={(e) => setTimeframe(e.target.value)}>
          {TIMEFRAMES.map(tf => <option key={tf} value={tf}>{tf}</option>)}
        </select>
        <select value={strategyName} onChange={(e) => setStrategyName(e.target.value)}>
          {strategies.map(s => <option key={s.name} value={s.name}>{s.display_name}</option>)}
        </select>
        <label className="checkbox-label" title="When enabled, uses the current forming candle for signals (like TradingView's 'On every tick'). When disabled, waits for the candle to close.">
          <input type="checkbox" checked={onEveryTick} onChange={(e) => setOnEveryTick(e.target.checked)} />
          Every tick
        </label>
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
                <div className="info-item">
                  <span className="label">Signal</span>
                  <span className={`value signal-${result.signal_name?.toLowerCase()}`}>
                    {result.signal_name || 'NONE'}
                  </span>
                </div>
                <div className="info-item">
                  <span className="label">Close</span>
                  <span className="value">${result.close?.toFixed(6)}</span>
                </div>
                <div className="info-item">
                  <span className="label">Strategy</span>
                  <span className="value">{result.strategy}</span>
                </div>
                <div className="info-item">
                  <span className="label">Position</span>
                  <span className="value">{result.position_status}</span>
                </div>
                {result.indicator_values && Object.entries(result.indicator_values).map(([k, v]) => (
                  <div className="info-item" key={k}>
                    <span className="label">{k}</span>
                    <span className="value">{typeof v === 'number' ? v.toFixed(6) : v}</span>
                  </div>
                ))}
              </div>
              {result.is_first_trigger && (
                <div className="first-trigger-alert">VIRGIN SIGNAL - First Ever Trigger!</div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
