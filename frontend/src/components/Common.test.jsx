import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import { StatusBadge, Card, Tabs, PnLCard, ErrorMessage } from './Common';

describe('StatusBadge', () => {
  it('renders active badge', () => {
    render(<StatusBadge active={true} label="Live" />);
    const badge = screen.getByText('Live');
    expect(badge.closest('.status-badge')).toHaveClass('active');
  });

  it('renders inactive badge', () => {
    render(<StatusBadge active={false} label="Offline" />);
    const badge = screen.getByText('Offline');
    expect(badge.closest('.status-badge')).toHaveClass('inactive');
  });
});

describe('Card', () => {
  it('renders title and children', () => {
    render(<Card title="Test Card">Card content</Card>);
    expect(screen.getByText('Test Card')).toBeInTheDocument();
    expect(screen.getByText('Card content')).toBeInTheDocument();
  });

  it('renders actions when provided', () => {
    render(<Card title="Test" actions={<button>Action</button>}>Body</Card>);
    expect(screen.getByText('Action')).toBeInTheDocument();
  });

  it('applies custom className', () => {
    const { container } = render(<Card title="Test" className="custom">Body</Card>);
    expect(container.querySelector('.card')).toHaveClass('custom');
  });
});

describe('Tabs', () => {
  const tabs = [
    { id: 'all', label: 'All', count: 10 },
    { id: 'virgin', label: 'Virgin', count: 3 },
  ];

  it('renders all tabs', () => {
    render(<Tabs tabs={tabs} activeTab="all" onChange={() => {}} />);
    expect(screen.getByText('All')).toBeInTheDocument();
    expect(screen.getByText('Virgin')).toBeInTheDocument();
  });

  it('shows count badges', () => {
    render(<Tabs tabs={tabs} activeTab="all" onChange={() => {}} />);
    expect(screen.getByText('10')).toBeInTheDocument();
    expect(screen.getByText('3')).toBeInTheDocument();
  });

  it('marks active tab', () => {
    render(<Tabs tabs={tabs} activeTab="virgin" onChange={() => {}} />);
    const virginBtn = screen.getByText('Virgin').closest('button');
    expect(virginBtn).toHaveClass('active');
  });

  it('calls onChange when clicked', () => {
    const onChange = vi.fn();
    render(<Tabs tabs={tabs} activeTab="all" onChange={onChange} />);
    fireEvent.click(screen.getByText('Virgin'));
    expect(onChange).toHaveBeenCalledWith('virgin');
  });
});

describe('PnLCard', () => {
  it('renders PnL values', () => {
    const pnl = { realized_pnl: 100.5, unrealized_pnl: -50.25, total_pnl: 50.25 };
    render(<PnLCard pnl={pnl} />);
    expect(screen.getByText('$100.50')).toBeInTheDocument();
    expect(screen.getByText('$-50.25')).toBeInTheDocument();
    expect(screen.getByText('$50.25')).toBeInTheDocument();
  });

  it('applies profit class for positive values', () => {
    const pnl = { realized_pnl: 100, unrealized_pnl: 50, total_pnl: 150 };
    render(<PnLCard pnl={pnl} />);
    const values = document.querySelectorAll('.pnl-value.profit');
    expect(values.length).toBe(3);
  });

  it('applies loss class for negative values', () => {
    const pnl = { realized_pnl: -100, unrealized_pnl: -50, total_pnl: -150 };
    render(<PnLCard pnl={pnl} />);
    const values = document.querySelectorAll('.pnl-value.loss');
    expect(values.length).toBe(3);
  });
});

describe('ErrorMessage', () => {
  it('renders nothing when no error', () => {
    const { container } = render(<ErrorMessage error={null} />);
    expect(container.innerHTML).toBe('');
  });

  it('renders error message', () => {
    render(<ErrorMessage error="Something went wrong" />);
    expect(screen.getByText('Something went wrong')).toBeInTheDocument();
  });

  it('calls onDismiss when dismiss clicked', () => {
    const onDismiss = vi.fn();
    render(<ErrorMessage error="Error!" onDismiss={onDismiss} />);
    const dismissBtn = screen.getByTitle('Dismiss');
    fireEvent.click(dismissBtn);
    expect(onDismiss).toHaveBeenCalled();
  });
});
