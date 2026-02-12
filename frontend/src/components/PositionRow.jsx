import React from 'react';

export function PositionRow({ position }) {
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
