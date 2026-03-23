import { useState, useEffect } from "react";
import { fetchTripCancellations } from "../api/client";
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
} from "recharts";

export default function CancellationSection({ filters }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [expandedRoute, setExpandedRoute] = useState(null);

  useEffect(() => {
    if (!filters.startDate || !filters.endDate) return;
    setLoading(true);
    setError(null);
    fetchTripCancellations(filters)
      .then(setData)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [filters.startDate, filters.endDate, filters.routeIds]);

  if (loading) return <div className="loading">Loading cancellation data...</div>;
  if (error) return <div className="error">Error: {error}</div>;
  if (!data) return null;

  const { summary, by_route, by_date } = data;

  return (
    <div className="cancellation-section">
      {/* Summary Cards */}
      <div className="summary-cards">
        <div className="summary-card neutral">
          <div className="card-value">{summary.total_scheduled?.toLocaleString()}</div>
          <div className="card-label">Total Scheduled</div>
        </div>
        <div className="summary-card bad">
          <div className="card-value">{summary.total_cancelled}</div>
          <div className="card-label">Cancelled Trips</div>
        </div>
        <div className={`summary-card ${summary.cancellation_rate > 5 ? "bad" : summary.cancellation_rate > 2 ? "warn" : "good"}`}>
          <div className="card-value">{summary.cancellation_rate}%</div>
          <div className="card-label">Cancellation Rate</div>
        </div>
        <div className="summary-card bad">
          <div className="card-value">{summary.total_impacted_bookings?.toLocaleString()}</div>
          <div className="card-label">Impacted Bookings</div>
        </div>
      </div>

      {/* Daily Trend */}
      <div className="chart-container">
        <h3>Daily Cancellations</h3>
        <ResponsiveContainer width="100%" height={300}>
          <BarChart data={by_date}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="date" tick={{ fontSize: 11 }} angle={-45} textAnchor="end" height={70} />
            <YAxis />
            <Tooltip />
            <Bar dataKey="cancelled" fill="#ef4444" name="Cancelled Trips" />
            <Bar dataKey="impacted_bookings" fill="#f59e0b" name="Impacted Bookings" />
          </BarChart>
        </ResponsiveContainer>
      </div>

      {/* Route Table with expandable trip details */}
      <div className="table-container">
        <h3>Route-wise Cancellations <span className="table-hint">(click a route to see trip details)</span></h3>
        <table>
          <thead>
            <tr>
              <th>Route</th>
              <th>Total Trips</th>
              <th>Cancelled</th>
              <th>Cancel Rate</th>
              <th>Impacted Bookings</th>
            </tr>
          </thead>
          <tbody>
            {by_route.map((r) => (
              <>
                <tr
                  key={r.route_id}
                  className="route-row-clickable"
                  onClick={() => setExpandedRoute(expandedRoute === r.route_id ? null : r.route_id)}
                >
                  <td className="route-name-link">
                    <span className="slot-expand">{expandedRoute === r.route_id ? "▼" : "▶"}</span>
                    {r.route_name || r.route_number || r.route_id}
                  </td>
                  <td>{r.total_trips}</td>
                  <td className="cell-bad">{r.cancelled_trips}</td>
                  <td className={r.cancel_rate > 5 ? "cell-bad" : r.cancel_rate > 2 ? "cell-warn" : ""}>
                    {r.cancel_rate}%
                  </td>
                  <td>{r.impacted_bookings}</td>
                </tr>

                {expandedRoute === r.route_id && r.trips && (
                  <tr key={`${r.route_id}-detail`}>
                    <td colSpan={5} style={{ padding: 0 }}>
                      <div className="slot-date-expand">
                        <table className="slot-date-table">
                          <thead>
                            <tr>
                              <th>Date</th>
                              <th>Trip ID</th>
                              <th>Slot</th>
                              <th>Reason</th>
                              <th>Vehicle</th>
                              <th>Impacted Bookings</th>
                            </tr>
                          </thead>
                          <tbody>
                            {r.trips
                              .sort((a, b) => (b.date || "").localeCompare(a.date || "") || (a.scheduled_time || "").localeCompare(b.scheduled_time || ""))
                              .map((t, i) => (
                              <tr key={i} className="slot-date-row">
                                <td>{t.date}</td>
                                <td className="trip-id-cell">{t.trip_id}</td>
                                <td>{t.scheduled_time}</td>
                                <td>{t.cancellation_reason || "—"}</td>
                                <td>{t.vehicle_no || "—"}</td>
                                <td className={t.impacted_bookings > 0 ? "cell-bad" : ""}>
                                  {t.impacted_bookings || 0}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </td>
                  </tr>
                )}
              </>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
