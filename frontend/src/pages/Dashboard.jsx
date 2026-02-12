import React from 'react';
import { Card, Tabs, PnLCard, StatusBadge } from '../components/Common';
import { SignalRow } from '../components/SignalRow';
import { PositionRow } from '../components/PositionRow';
import { ScannerControls } from '../components/ScannerControls';
import { SymbolChecker } from '../components/SymbolChecker';
import { useSortable } from '../hooks/useSortable';

export function Dashboard({
  pnl, signals, virginSignals, positions,
  signalTab, setSignalTab,
  scannerRunning, scannerConfig, setScannerConfig,
  onStartScanner, onStopScanner,
  strategies, scannerLogs,
  onClearSignals, onDeleteSignal,
}) {
  const displayedSignals = signalTab === 'virgin' ? virginSignals : signals;
  const { sortedData: sortedSignals, getSortProps: getSignalSortProps } = useSortable(displayedSignals);
  const { sortedData: sortedPositions, getSortProps: getPosSortProps } = useSortable(positions);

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
          logs={scannerLogs}
        />
      </Card>

      <div className="dashboard-grid">
        <Card
          title="Recent Signals"
          className="signals-card"
          actions={
            <div className="card-actions-group">
              <Tabs
                tabs={[
                  { id: 'all', label: 'All', count: signals.length },
                  { id: 'virgin', label: 'Virgin', count: virginSignals.length },
                ]}
                activeTab={signalTab}
                onChange={setSignalTab}
              />
              {signals.length > 0 && (
                <button className="btn btn-sm btn-danger" onClick={onClearSignals} title="Clear all signals">
                  Clear All
                </button>
              )}
            </div>
          }
        >
          <div className="table-container">
            <table>
              <thead>
                <tr>
                  <th {...getSignalSortProps('symbol')}>Symbol</th>
                  <th {...getSignalSortProps('exchange')}>Exchange</th>
                  <th {...getSignalSortProps('timeframe')}>TF</th>
                  <th {...getSignalSortProps('signal_type')}>Signal</th>
                  <th {...getSignalSortProps('price')}>Price</th>
                  <th {...getSignalSortProps('strategy_name')}>Strategy</th>
                  <th {...getSignalSortProps('timestamp')}>Time</th>
                  <th {...getSignalSortProps('executed')}>Status</th>
                </tr>
              </thead>
              <tbody>
                {(sortedSignals || []).slice(0, 10).map((s, i) => (
                  <SignalRow key={s.id || i} signal={s} onDelete={onDeleteSignal} />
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
                <tr>
                  <th {...getPosSortProps('symbol')}>Symbol</th>
                  <th {...getPosSortProps('exchange')}>Exchange</th>
                  <th {...getPosSortProps('timeframe')}>TF</th>
                  <th {...getPosSortProps('quantity')}>Qty</th>
                  <th {...getPosSortProps('entry_price')}>Entry</th>
                  <th {...getPosSortProps('current_price')}>Current</th>
                  <th {...getPosSortProps('unrealized_pnl')}>PnL</th>
                </tr>
              </thead>
              <tbody>
                {(sortedPositions || []).map((p, i) => (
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
