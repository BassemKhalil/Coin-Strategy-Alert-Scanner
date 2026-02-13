import React, { useRef, useEffect } from 'react';
import { EXCHANGES, TIMEFRAMES } from '../config';

export function ScannerControls({ config, setConfig, running, onStart, onStop, strategies, logs }) {
  const currentStrategy = strategies.find(s => s.name === config.strategy_name);
  const strategyParams = currentStrategy?.parameters || [];
  const logRef = useRef(null);

  useEffect(() => {
    if (logRef.current) {
      logRef.current.scrollTop = logRef.current.scrollHeight;
    }
  }, [logs]);

  return (
    <div className="scanner-controls">
      <div className="control-group">
        <label>Strategy</label>
        <select
          value={config.strategy_name}
          onChange={(e) => {
            const strat = strategies.find(s => s.name === e.target.value);
            const defaults = {};
            if (strat) strat.parameters.forEach(p => { defaults[p.name] = p.default; });
            setConfig({ ...config, strategy_name: e.target.value, strategy_params: defaults });
          }}
          disabled={running}
        >
          {strategies.map(s => (
            <option key={s.name} value={s.name}>{s.display_name}</option>
          ))}
        </select>
        {currentStrategy && (
          <span className="strategy-desc">{currentStrategy.description}</span>
        )}
      </div>

      <div className="control-group">
        <label>Exchanges</label>
        <div className="checkbox-group">
          {EXCHANGES.map(ex => (
            <label key={ex.id} className="checkbox-label">
              <input type="checkbox" checked={config.exchanges.includes(ex.id)}
                onChange={(e) => setConfig({
                  ...config,
                  exchanges: e.target.checked
                    ? [...config.exchanges, ex.id]
                    : config.exchanges.filter(x => x !== ex.id),
                })}
                disabled={running} />
              {ex.name}
            </label>
          ))}
        </div>
      </div>

      <div className="control-group">
        <label>Timeframes</label>
        <div className="checkbox-group">
          {TIMEFRAMES.map(tf => (
            <label key={tf} className="checkbox-label">
              <input type="checkbox" checked={config.timeframes.includes(tf)}
                onChange={(e) => setConfig({
                  ...config,
                  timeframes: e.target.checked
                    ? [...config.timeframes, tf]
                    : config.timeframes.filter(x => x !== tf),
                })}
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
          <label>Signal Timing</label>
          <label className="checkbox-label" title="When enabled, uses the current forming candle for signals (like TradingView's 'On every tick'). When disabled, waits for the candle to close.">
            <input
              type="checkbox"
              checked={config.on_every_tick || false}
              onChange={(e) => setConfig({ ...config, on_every_tick: e.target.checked })}
              disabled={running}
            />
            On every tick
          </label>
        </div>
        {strategyParams.map(param => (
          <div className="control-group" key={param.name}>
            <label>{param.display_name}</label>
            {param.param_type === 'bool' ? (
              <label className="checkbox-label">
                <input
                  type="checkbox"
                  checked={config.strategy_params?.[param.name] ?? param.default}
                  onChange={(e) => setConfig({
                    ...config,
                    strategy_params: { ...config.strategy_params, [param.name]: e.target.checked },
                  })}
                  disabled={running}
                />
                {param.description}
              </label>
            ) : (
              <input
                type="number"
                step={param.step || (param.param_type === 'float' ? 0.001 : 1)}
                value={config.strategy_params?.[param.name] ?? param.default}
                onChange={(e) => {
                  const val = param.param_type === 'int' ? parseInt(e.target.value) : parseFloat(e.target.value);
                  setConfig({
                    ...config,
                    strategy_params: { ...config.strategy_params, [param.name]: val },
                  });
                }}
                disabled={running}
                min={param.min_value ?? undefined}
                max={param.max_value ?? undefined}
              />
            )}
          </div>
        ))}
      </div>

      <div className="scanner-actions">
        {!running ? (
          <button className="btn btn-primary" onClick={onStart}>{'\u25B6'} Start Scanner</button>
        ) : (
          <button className="btn btn-danger" onClick={onStop}>{'\u25A0'} Stop Scanner</button>
        )}
      </div>

      {logs && logs.length > 0 && (
        <div className="scanner-log" ref={logRef}>
          {logs.map((log, i) => (
            <div key={i} className="scanner-log-line">
              <span className="log-time">
                {log.timestamp ? new Date(log.timestamp).toLocaleTimeString() : ''}
              </span>
              <span className="log-msg">{log.message}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
