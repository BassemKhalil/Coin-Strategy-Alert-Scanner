import React from 'react';
import { Card, Tabs, PnLCard, StatusBadge } from '../components/Common';
import { SignalRow } from '../components/SignalRow';
import { PositionRow } from '../components/PositionRow';
import { ScannerControls } from '../components/ScannerControls';
import { SymbolChecker } from '../components/SymbolChecker';

export function Dashboard({
  pnl, signals, virginSignals, positions,
  signalTab, setSignalTab,
  scannerRunning, scannerConfig, setScannerConfig,
  onStartScanner, onStopScanner,
  strategies,
}) {
  const displayedSignals = signalTab === 'virgin' ? virginSignals : signals;

  return (
    <div className="dashboard">
      <div className="dashboard-top">
        <Card title="Total PnL" className="pnl-summary">
          <PnLCard pnl={pnl} />
        </Card>
        <Card title="Quick Check" className="quick-check">
          <SymbolChecker strategies={strategies} />
        </Card>
      </div>

      <Card
        title="Scanner Controls"
        className="scanner-card"
        actions={<StatusBadge active={scannerRunning} label={scannerRunning ? 'Running' : 'Stopped'} />}
      >
        <ScannerControls
          config={scannerConfig}
          setConfig={setScannerConfig}
          running={scannerRunning}
          onStart={onStartScanner}
          onStop={onStopScanner}
          strategies={strategies}
        />
      </Card>

      <div className="dashboard-grid">
        <Card
          title="Recent Signals"
          className="signals-card"
          actions={
            <Tabs
              tabs={[
                { id: 'all', label: 'All', count: signals.length },
                { id: 'virgin', label: 'Virgin', count: virginSignals.length },
              ]}
              activeTab={signalTab}
              onChange={setSignalTab}
            />
          }
        >
          <div className="table-container">
            <table>
              <thead>
                <tr><th>Symbol</th><th>Exchange</th><th>TF</th><th>Signal</th><th>Price</th><th>Strategy</th><th>Time</th><th>Status</th></tr>
              </thead>
              <tbody>
                {displayedSignals.slice(0, 10).map((s, i) => (
                  <SignalRow key={s.id || i} signal={s} />
                ))}
                {displayedSignals.length === 0 && (
                  <tr><td colSpan="8" className="empty">No signals yet</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </Card>

        <Card title="Open Positions" className="positions-card">
          <div className="table-container">
            <table>
              <thead>
                <tr><th>Symbol</th><th>Exchange</th><th>TF</th><th>Qty</th><th>Entry</th><th>Current</th><th>PnL</th></tr>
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
  );
}
