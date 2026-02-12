import React, { useState } from 'react';
import { Card, Tabs, StatusBadge } from '../components/Common';
import { SignalRow } from '../components/SignalRow';
import { ScannerControls } from '../components/ScannerControls';
import { useSortable } from '../hooks/useSortable';

export function SignalsPage({
  signals, virginSignals, signalTab, setSignalTab, onClearSignals, onDeleteSignal,
  scannerRunning, scannerConfig, setScannerConfig,
  onStartScanner, onStopScanner,
  strategies, scannerLogs,
}) {
  const displayedSignals = signalTab === 'virgin' ? virginSignals : signals;
  const { sortedData, getSortProps } = useSortable(displayedSignals);
  const [selectedIds, setSelectedIds] = useState(new Set());

  const toggleSelect = (id) => {
    setSelectedIds(prev => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const toggleAll = () => {
    if (selectedIds.size === displayedSignals.length) {
      setSelectedIds(new Set());
    } else {
      setSelectedIds(new Set(displayedSignals.map(s => s.id)));
    }
  };

  const deleteSelected = () => {
    if (selectedIds.size === 0) return;
    selectedIds.forEach(id => onDeleteSignal && onDeleteSignal(id));
    setSelectedIds(new Set());
  };

  return (
    <div className="signal-scanner-page">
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

    <Card
      title="All Signals"
      actions={
        <div className="card-actions-group">
          <Tabs
            tabs={[
              { id: 'all', label: 'All Buy Signals', count: signals.length },
              { id: 'virgin', label: 'Virgin Signals Only', count: virginSignals.length },
            ]}
            activeTab={signalTab}
            onChange={setSignalTab}
          />
          <div className="signal-actions">
            {selectedIds.size > 0 && (
              <button className="btn btn-sm btn-danger" onClick={deleteSelected}>
                Delete ({selectedIds.size})
              </button>
            )}
            {displayedSignals.length > 0 && (
              <button className="btn btn-sm btn-danger" onClick={onClearSignals}>
                Clear All
              </button>
            )}
          </div>
        </div>
      }
    >
      <div className="table-container full">
        <table>
          <thead>
            <tr>
              <th className="th-checkbox">
                <input
                  type="checkbox"
                  checked={displayedSignals.length > 0 && selectedIds.size === displayedSignals.length}
                  onChange={toggleAll}
                />
              </th>
              <th {...getSortProps('symbol')}>Symbol</th>
              <th {...getSortProps('exchange')}>Exchange</th>
              <th {...getSortProps('timeframe')}>Timeframe</th>
              <th {...getSortProps('signal_type')}>Signal</th>
              <th {...getSortProps('price')}>Price</th>
              <th {...getSortProps('strategy_name')}>Strategy</th>
              <th {...getSortProps('timestamp')}>Time</th>
              <th {...getSortProps('executed')}>Status</th>
            </tr>
          </thead>
          <tbody>
            {(sortedData || []).map((s, i) => (
              <SignalRow
                key={s.id || i}
                signal={s}
                onDelete={onDeleteSignal}
                selectable
                selected={selectedIds.has(s.id)}
                onToggleSelect={() => toggleSelect(s.id)}
              />
            ))}
            {displayedSignals.length === 0 && (
              <tr><td colSpan="9" className="empty">No signals yet</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </Card>
    </div>
  );
}
