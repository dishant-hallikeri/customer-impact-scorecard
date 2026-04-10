import { useState } from "react";

export default function BuswiseMetrics({ data, loading, error }) {
  const [busSearch, setBusSearch] = useState("");
  const [sortField, setSortField] = useState("total_bookings");
  const [sortAsc, setSortAsc] = useState(false);

  if (loading) return <div className="loading">Loading buswise metrics...</div>;
  if (error) return <div className="error">Error: {error}</div>;
  if (!data) return <div className="loading">Click Apply to load data</div>;

  const { summary, by_date, by_bus } = data;

  if (!summary || !summary.total_buses) return <div className="loading">No data found for selected filters</div>;

  const handleSort = (field) => {
    if (sortField === field) setSortAsc(!sortAsc);
    else { setSortField(field); setSortAsc(false); }
  };

  const filteredBuses = (by_bus || [])
    .filter((b) =>
      !busSearch ||
      b.bus_number?.toLowerCase().includes(busSearch.toLowerCase()) ||
      b.route_name?.toLowerCase().includes(busSearch.toLowerCase())
    )
    .sort((a, b) => {
      const av = a[sortField] ?? 0, bv = b[sortField] ?? 0;
      return sortAsc ? av - bv : bv - av;
    });

  const sortIcon = (field) =>
    sortField === field ? (sortAsc ? " ↑" : " ↓") : "";

  return (
    <div className="buswise-metrics">
      {/* Summary Cards */}
      <div className="summary-cards">
        <div className="summary-card">
          <div className="summary-value">{summary.total_buses?.toLocaleString()}</div>
          <div className="summary-label">Total Buses</div>
        </div>
        <div className="summary-card">
          <div className="summary-value">{summary.total_trips?.toLocaleString()}</div>
          <div className="summary-label">Total Trips</div>
        </div>
        <div className="summary-card">
          <div className="summary-value">{summary.total_bookings?.toLocaleString()}</div>
          <div className="summary-label">Total Bookings</div>
        </div>
        <div className="summary-card">
          <div className="summary-value">{summary.avg_bookings_per_trip}</div>
          <div className="summary-label">Avg Bookings/Trip</div>
        </div>
      </div>

      {/* Daily Trend Table */}
      {by_date && by_date.length > 0 && (
        <div className="metric-section">
          <h3>Daily Trend</h3>
          <div className="table-wrapper">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Buses</th>
                  <th>Trips</th>
                  <th>Bookings</th>
                  <th>Avg Bookings/Trip</th>
                </tr>
              </thead>
              <tbody>
                {by_date.map((row) => (
                  <tr key={row.date}>
                    <td>{row.date}</td>
                    <td>{row.buses}</td>
                    <td>{row.total_trips}</td>
                    <td>{row.total_bookings?.toLocaleString()}</td>
                    <td>{row.avg_bookings_per_trip}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Bus-wise Table */}
      <div className="metric-section">
        <div className="section-header">
          <h3>Bus-wise Breakdown</h3>
          <input
            type="text"
            placeholder="Search bus or route..."
            value={busSearch}
            onChange={(e) => setBusSearch(e.target.value)}
            className="bus-search-input"
          />
        </div>
        <div className="table-wrapper">
          <table className="data-table">
            <thead>
              <tr>
                <th>Bus Number</th>
                <th>Route</th>
                <th onClick={() => handleSort("days_active")} className="sortable">
                  Days Active{sortIcon("days_active")}
                </th>
                <th onClick={() => handleSort("total_trips")} className="sortable">
                  Trips{sortIcon("total_trips")}
                </th>
                <th onClick={() => handleSort("total_bookings")} className="sortable">
                  Bookings{sortIcon("total_bookings")}
                </th>
                <th onClick={() => handleSort("avg_bookings_per_trip")} className="sortable">
                  Avg/Trip{sortIcon("avg_bookings_per_trip")}
                </th>
              </tr>
            </thead>
            <tbody>
              {filteredBuses.map((row, i) => (
                <tr key={i}>
                  <td className="mono">{row.bus_number || "—"}</td>
                  <td>{row.route_name}</td>
                  <td>{row.days_active}</td>
                  <td>{row.total_trips}</td>
                  <td>{row.total_bookings?.toLocaleString()}</td>
                  <td>{row.avg_bookings_per_trip}</td>
                </tr>
              ))}
              {filteredBuses.length === 0 && (
                <tr><td colSpan={6} className="empty-row">No buses found</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
