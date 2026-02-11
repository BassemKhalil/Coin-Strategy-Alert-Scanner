import React from 'react';
import { Card } from '../components/Common';
import { NewListingRow, UpcomingListingRow, AddUpcomingListingForm } from '../components/ListingRows';

export function ListingsPage({
  newListings, upcomingListings, loadingListings,
  onLoadListings, onAddUpcomingListing, onDeleteUpcomingListing,
}) {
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
              <tr><th>Symbol</th><th>Exchange</th><th>Countdown</th><th>Listing Date</th><th>Link</th><th></th></tr>
            </thead>
            <tbody>
              {upcomingListings.map((l, i) => (
                <UpcomingListingRow key={l.id || i} listing={l} onDelete={onDeleteUpcomingListing} />
              ))}
              {upcomingListings.length === 0 && (
                <tr><td colSpan="6" className="empty">No upcoming listings</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </Card>

      <Card title="Recently Listed (Last 30 Days)" className="new-listings-card">
        <div className="table-container">
          <table>
            <thead>
              <tr><th>Symbol</th><th>Exchange</th><th>Listed</th><th>First Price</th><th>Current</th><th>Change</th></tr>
            </thead>
            <tbody>
              {newListings.slice(0, 20).map((l, i) => (
                <NewListingRow key={`${l.symbol}-${l.exchange}-${i}`} listing={l} />
              ))}
              {newListings.length === 0 && (
                <tr>
                  <td colSpan="6" className="empty">
                    {loadingListings ? 'Loading...' : 'No new listings'}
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
