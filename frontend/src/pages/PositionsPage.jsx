import React from 'react';
import { Card } from '../components/Common';
import { PositionRow } from '../components/PositionRow';

export function PositionsPage({ positions }) {
  return (
    <Card title="All Positions">
      <div className="table-container full">
        <table>
          <thead>
            <tr><th>Symbol</th><th>Exchange</th><th>Timeframe</th><th>Quantity</th><th>Entry</th><th>Current</th><th>PnL</th></tr>
          </thead>
          <tbody>
            {positions.map((p, i) => (
              <PositionRow key={p.id || i} position={p} />
            ))}
            {positions.length === 0 && (
              <tr><td colSpan="7" className="empty">No positions</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </Card>
  );
}
