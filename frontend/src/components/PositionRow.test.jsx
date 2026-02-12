import React from 'react';
import { render, screen } from '@testing-library/react';
import { describe, it, expect } from 'vitest';

// Read the PositionRow first
import { PositionRow } from './PositionRow';

const renderInTable = (ui) => {
  return render(<table><tbody>{ui}</tbody></table>);
};

describe('PositionRow', () => {
  const basePosition = {
    symbol: 'ETHUSDT',
    exchange: 'binance',
    timeframe: '4h',
    quantity: 1.5,
    entry_price: 3000.0,
    current_price: 3300.0,
    unrealized_pnl: 450.0,
    unrealized_pnl_pct: 15.0,
    entry_time: '2024-06-01T12:00:00',
    status: 'OPEN',
  };

  it('renders symbol and exchange', () => {
    renderInTable(<PositionRow position={basePosition} />);
    expect(screen.getByText('ETHUSDT')).toBeInTheDocument();
    expect(screen.getByText('binance')).toBeInTheDocument();
  });

  it('shows profit styling for positive PnL', () => {
    renderInTable(<PositionRow position={basePosition} />);
    const pnlElements = document.querySelectorAll('.pnl.profit');
    expect(pnlElements.length).toBeGreaterThan(0);
  });

  it('shows loss styling for negative PnL', () => {
    const lossPosition = { ...basePosition, unrealized_pnl: -200, unrealized_pnl_pct: -6.67 };
    renderInTable(<PositionRow position={lossPosition} />);
    const pnlElements = document.querySelectorAll('.pnl.loss');
    expect(pnlElements.length).toBeGreaterThan(0);
  });
});
