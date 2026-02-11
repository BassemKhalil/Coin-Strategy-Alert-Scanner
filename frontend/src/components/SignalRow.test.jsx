import React from 'react';
import { render, screen } from '@testing-library/react';
import { describe, it, expect } from 'vitest';
import { SignalRow } from './SignalRow';

const renderInTable = (ui) => {
  return render(<table><tbody>{ui}</tbody></table>);
};

describe('SignalRow', () => {
  const baseSignal = {
    symbol: 'BTCUSDT',
    exchange: 'binance',
    timeframe: '1d',
    signal_type: 'LONG_ENTRY',
    price: 50000.123456,
    strategy_name: 'gaussian_channel',
    timestamp: '2024-06-15T10:30:00',
    executed: false,
    is_first_trigger: false,
    signal_category: 'ALL',
  };

  it('renders symbol and exchange', () => {
    renderInTable(<SignalRow signal={baseSignal} />);
    expect(screen.getByText('BTCUSDT')).toBeInTheDocument();
    expect(screen.getByText('binance')).toBeInTheDocument();
  });

  it('shows entry signal styling', () => {
    renderInTable(<SignalRow signal={baseSignal} />);
    const row = screen.getByText('BTCUSDT').closest('tr');
    expect(row).toHaveClass('signal-entry');
  });

  it('shows exit signal styling', () => {
    const exitSignal = { ...baseSignal, signal_type: 'LONG_EXIT' };
    renderInTable(<SignalRow signal={exitSignal} />);
    const row = screen.getByText('BTCUSDT').closest('tr');
    expect(row).toHaveClass('signal-exit');
  });

  it('shows VIRGIN badge for first trigger', () => {
    const virginSignal = { ...baseSignal, is_first_trigger: true, signal_category: 'VIRGIN' };
    renderInTable(<SignalRow signal={virginSignal} />);
    expect(screen.getByText('VIRGIN')).toBeInTheDocument();
    const row = screen.getByText('BTCUSDT').closest('tr');
    expect(row).toHaveClass('virgin-signal');
  });

  it('shows strategy badge', () => {
    renderInTable(<SignalRow signal={baseSignal} />);
    expect(screen.getByText('gaussian_channel')).toBeInTheDocument();
  });

  it('shows pending status when not executed', () => {
    renderInTable(<SignalRow signal={baseSignal} />);
    expect(screen.getByText('Pending')).toBeInTheDocument();
  });

  it('shows executed status', () => {
    const executedSignal = { ...baseSignal, executed: true };
    renderInTable(<SignalRow signal={executedSignal} />);
    expect(screen.getByText('Executed')).toBeInTheDocument();
  });
});
