import React from 'react';
import { Card } from '../components/Common';
import { PositionRow } from '../components/PositionRow';
import { useSortable } from '../hooks/useSortable';

export function PositionsPage({ positions }) {
  const { sortedData, getSortProps } = useSortable(positions);

  return (
    <Card title="All Positions">
      <div className="table-container full">
        <table>
          <thead>
            <tr>
              <th {...getSortProps('symbol')}>Symbol</th>
              <th {...getSortProps('exchange')}>Exchange</th>
              <th {...getSortProps('timeframe')}>Timeframe</th>
              <th {...getSortProps('quantity')}>Quantity</th>
              <th {...getSortProps('entry_price')}>Entry</th>
              <th {...getSortProps('current_price')}>Current</th>
              <th {...getSortProps('unrealized_pnl')}>PnL</th>
            </tr>
          </thead>
          <tbody>
            {(sortedData || []).map((p, i) => (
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
