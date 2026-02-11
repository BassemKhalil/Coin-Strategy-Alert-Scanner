import React from 'react';
import { StatusBadge } from './Common';

export function SignalRow({ signal }) {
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
      <td>
        <span className={`signal-type ${isEntry ? 'buy' : 'sell'}`}>
          {isEntry ? '\u25B2 LONG' : '\u25BC EXIT'}
        </span>
      </td>
      <td className="price">${signal.price?.toFixed(6)}</td>
      <td><span className="strategy-badge">{signal.strategy_name || 'gaussian_channel'}</span></td>
      <td className="timestamp">{new Date(signal.timestamp).toLocaleString()}</td>
      <td><StatusBadge active={signal.executed} label={signal.executed ? 'Executed' : 'Pending'} /></td>
    </tr>
  );
}
