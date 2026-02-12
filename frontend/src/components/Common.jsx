import React from 'react';

export function StatusBadge({ active, label }) {
  return (
    <span className={`status-badge ${active ? 'active' : 'inactive'}`}>
      <span className="status-dot"></span>
      {label}
    </span>
  );
}

export function Card({ title, children, className = '', actions }) {
  return (
    <div className={`card ${className}`}>
      <div className="card-header">
        <h3>{title}</h3>
        {actions && <div className="card-actions">{actions}</div>}
      </div>
      <div className="card-body">{children}</div>
    </div>
  );
}

export function Tabs({ tabs, activeTab, onChange }) {
  return (
    <div className="tabs">
      {tabs.map(tab => (
        <button
          key={tab.id}
          className={`tab ${activeTab === tab.id ? 'active' : ''}`}
          onClick={() => onChange(tab.id)}
        >
          {tab.label}
          {tab.count !== undefined && <span className="tab-count">{tab.count}</span>}
        </button>
      ))}
    </div>
  );
}

export function PnLCard({ pnl }) {
  return (
    <div className="pnl-card">
      <div className="pnl-row">
        <div className="pnl-item">
          <span className="pnl-label">Realized</span>
          <span className={`pnl-value ${pnl.realized_pnl >= 0 ? 'profit' : 'loss'}`}>
            ${pnl.realized_pnl?.toFixed(2)}
          </span>
        </div>
        <div className="pnl-item">
          <span className="pnl-label">Unrealized</span>
          <span className={`pnl-value ${pnl.unrealized_pnl >= 0 ? 'profit' : 'loss'}`}>
            ${pnl.unrealized_pnl?.toFixed(2)}
          </span>
        </div>
        <div className="pnl-item total">
          <span className="pnl-label">Total</span>
          <span className={`pnl-value ${pnl.total_pnl >= 0 ? 'profit' : 'loss'}`}>
            ${pnl.total_pnl?.toFixed(2)}
          </span>
        </div>
      </div>
    </div>
  );
}

export function ErrorMessage({ error, onDismiss }) {
  if (!error) return null;
  return (
    <div className="error-banner">
      <span className="error-icon">!</span>
      <span className="error-text">{error}</span>
      {onDismiss && (
        <button className="btn-icon" onClick={onDismiss} title="Dismiss">&#x2715;</button>
      )}
    </div>
  );
}
