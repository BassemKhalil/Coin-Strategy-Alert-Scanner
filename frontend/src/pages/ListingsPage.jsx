import React from 'react';
import { Card } from '../components/Common';
import { NewListingRow, UpcomingListingRow, AddUpcomingListingForm } from '../components/ListingRows';
import { useSortable } from '../hooks/useSortable';

export function ListingsPage({
  newListings, upcomingListings, loadingListings,
  onLoadListings, onAddUpcomingListing, onDeleteUpcomingListing,
}) {
  const { sortedData: sortedUpcoming, getSortProps: getUpcomingSortProps } = useSortable(upcomingListings);
  const { sortedData: sortedNew, getSortProps: getNewSortProps } = useSortable(newListings);

  return (
    <div className="listings-page">
      <Card
        title="Upcoming Listings"
        className="upcoming-card"
        actions={
          <button className="btn btn-secondary" onClick={onLoadListings} disabled={loadingListings}>
            {loadingListings ? 'Loading...' : '\u21BB Refresh'}
          </button>
        }
      >
        <AddUpcomingListingForm onAdd={onAddUpcomingListing} />
        <div className="table-container">
          <table>
            <thead>
              <tr>
                <th {...getUpcomingSortProps('symbol')}>Symbol</th>
                <th {...getUpcomingSortProps('exchange')}>Exchange</th>
                <th {...getUpcomingSortProps('countdown_hours')}>Countdown</th>
                <th {...getUpcomingSortProps('listing_date')}>Listing Date</th>
                <th>Link</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {(sortedUpcoming || []).map((l, i) => (
                <UpcomingListingRow key={l.id || i} listing={l} onDelete={onDeleteUpcomingListing} />
              ))}
              {upcomingListings.length === 0 && (
                <tr><td colSpan="6" className="empty">No upcoming listings. Add one above or click Refresh.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </Card>

      <Card title="Recently Listed (Last 30 Days)" className="new-listings-card">
        <div className="table-container">
          <table>
            <thead>
              <tr>
                <th {...getNewSortProps('symbol')}>Symbol</th>
                <th {...getNewSortProps('exchange')}>Exchange</th>
                <th {...getNewSortProps('days_since_listing')}>Listed</th>
                <th {...getNewSortProps('first_price')}>First Price</th>
                <th {...getNewSortProps('current_price')}>Current</th>
                <th {...getNewSortProps('price_change_pct')}>Change</th>
              </tr>
            </thead>
            <tbody>
              {(sortedNew || []).slice(0, 50).map((l, i) => (
                <NewListingRow key={`${l.symbol}-${l.exchange}-${i}`} listing={l} />
              ))}
              {newListings.length === 0 && (
                <tr>
                  <td colSpan="6" className="empty">
                    {loadingListings ? 'Loading new listings... This may take a moment.' : 'No new listings found. Click Refresh above to scan exchanges.'}
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
