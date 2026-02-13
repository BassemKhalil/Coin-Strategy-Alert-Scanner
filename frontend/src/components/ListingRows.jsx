import React, { useState } from 'react';
import { EXCHANGES } from '../config';

export function NewListingRow({ listing }) {
  const changeClass = (listing.price_change_pct || 0) >= 0 ? 'profit' : 'loss';
  return (
    <tr>
      <td><span className="symbol">{listing.symbol}</span></td>
      <td><span className="exchange-badge">{listing.exchange}</span></td>
      <td>{listing.days_since_listing}d ago</td>
      <td className="price">${listing.first_price?.toFixed(6) || '-'}</td>
      <td className="price">${listing.current_price?.toFixed(6) || '-'}</td>
      <td className={`pnl ${changeClass}`}>
        {listing.price_change_pct
          ? `${listing.price_change_pct >= 0 ? '+' : ''}${listing.price_change_pct.toFixed(1)}%`
          : '-'}
      </td>
    </tr>
  );
}

export function UpcomingListingRow({ listing, onDelete }) {
  const countdownUrl = listing.countdown_url || listing.announcement_url;
  return (
    <tr>
      <td><span className="symbol">{listing.symbol}</span></td>
      <td><span className="exchange-badge">{listing.exchange}</span></td>
      <td className="countdown">
        {countdownUrl ? (
          <a href={countdownUrl} target="_blank" rel="noopener noreferrer" className="countdown-link">
            View Countdown &#x2197;
          </a>
        ) : (
          <span className="countdown-badge">Pending</span>
        )}
      </td>
      <td>{listing.listing_date ? new Date(listing.listing_date).toLocaleString() : 'See announcement'}</td>
      <td>
        {listing.announcement_url && (
          <a href={listing.announcement_url} target="_blank" rel="noopener noreferrer" className="link">
            Announcement &#x2197;
          </a>
        )}
      </td>
      <td>
        <button className="btn-icon" onClick={() => onDelete(listing.id)} title="Delete">&#x2715;</button>
      </td>
    </tr>
  );
}

export function AddUpcomingListingForm({ onAdd }) {
  const [form, setForm] = useState({
    symbol: '', exchange: 'binance', listing_date: '', announcement_url: '', notes: '',
  });
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!form.symbol || !form.listing_date) return;
    setSubmitting(true);
    try {
      await onAdd({
        ...form,
        symbol: form.symbol.toUpperCase(),
        base_asset: form.symbol.toUpperCase(),
        trading_pairs: `${form.symbol.toUpperCase()}USDT`,
      });
      setForm({ symbol: '', exchange: 'binance', listing_date: '', announcement_url: '', notes: '' });
    } catch (error) {
      alert('Failed to add listing: ' + error.message);
    }
    setSubmitting(false);
  };

  return (
    <form className="add-listing-form" onSubmit={handleSubmit}>
      <div className="form-row">
        <input type="text" placeholder="Symbol (e.g., BTC)" value={form.symbol}
          onChange={(e) => setForm({ ...form, symbol: e.target.value.toUpperCase() })} required />
        <select value={form.exchange} onChange={(e) => setForm({ ...form, exchange: e.target.value })}>
          {EXCHANGES.map(ex => <option key={ex.id} value={ex.id}>{ex.name}</option>)}
        </select>
        <input type="datetime-local" value={form.listing_date}
          onChange={(e) => setForm({ ...form, listing_date: e.target.value })} required />
      </div>
      <div className="form-row">
        <input type="url" placeholder="Announcement URL (optional)" value={form.announcement_url}
          onChange={(e) => setForm({ ...form, announcement_url: e.target.value })} style={{ flex: 2 }} />
        <button type="submit" className="btn btn-primary" disabled={submitting}>
          {submitting ? 'Adding...' : '+ Add Listing'}
        </button>
      </div>
    </form>
  );
}
