import React from 'react';
import { Card, Tabs } from '../components/Common';
import { SignalRow } from '../components/SignalRow';

export function SignalsPage({ signals, virginSignals, signalTab, setSignalTab }) {
  const displayedSignals = signalTab === 'virgin' ? virginSignals : signals;

  return (
    <Card
      title="All Signals"
      actions={
        <Tabs
          tabs={[
            { id: 'all', label: 'All Buy Signals', count: signals.length },
            { id: 'virgin', label: 'Virgin Signals Only', count: virginSignals.length },
          ]}
          activeTab={signalTab}
          onChange={setSignalTab}
        />
      }
    >
      <div className="table-container full">
        <table>
          <thead>
            <tr><th>Symbol</th><th>Exchange</th><th>Timeframe</th><th>Signal</th><th>Price</th><th>Strategy</th><th>Time</th><th>Status</th></tr>
          </thead>
          <tbody>
            {displayedSignals.map((s, i) => (
              <SignalRow key={s.id || i} signal={s} />
            ))}
            {displayedSignals.length === 0 && (
              <tr><td colSpan="8" className="empty">No signals yet</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </Card>
  );
}
