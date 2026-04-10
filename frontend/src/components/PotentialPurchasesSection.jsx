import { useState } from "react";
import { fetchPotentialPurchases } from "../api/client";

function urgencyColor(daysRemaining) {
  if (daysRemaining <= 3) return "#ef4444";
  if (daysRemaining <= 7) return "#f59e0b";
  return "#22c55e";
}

export default function PotentialPurchasesSection({ startDate, endDate }) {
  const [users, setUsers] = useState([]);
  const [totalCount, setTotalCount] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [loaded, setLoaded] = useState(false);

  const handleApply = async () => {
    setLoading(true);
    setError(null);
    try {
      const result = await fetchPotentialPurchases({
        expiredStartDate: startDate,
        expiredEndDate: endDate,
      });
      setUsers(result.users || []);
      setTotalCount(result.total_count || 0);
      setLoaded(true);
    } catch (err) {
      setError(err.response?.data?.detail || err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="lifecycle-section">
      <div className="potential-header">
        <p className="potential-desc">
          Users whose passes expired within the selected window and haven't repurchased yet (within 14-day awaiting window).
          Sorted by urgency — closest to churning first.
        </p>
        <button className="apply-btn" onClick={handleApply} disabled={loading}>
          {loading ? "Loading..." : loaded ? "Refresh" : "Load Potential Users"}
        </button>
      </div>

      {error && <div className="error">Error: {error}</div>}

      {loaded && (
        <div className="potential-summary">
          <span className="pass-kpi-value">{totalCount.toLocaleString()}</span>
          <span className="pass-kpi-label">Awaiting Repurchase</span>
        </div>
      )}

      {users.length > 0 && (
        <div className="pass-table-wrap">
          <table className="pass-table">
            <thead>
              <tr>
                <th>User ID</th>
                <th>Linked Phones</th>
                <th>Last Pass</th>
                <th>Type</th>
                <th>Daily Rate</th>
                <th>Fare</th>
                <th>Rides</th>
                <th>Expired On</th>
                <th>Days Since</th>
                <th>Days Left</th>
              </tr>
            </thead>
            <tbody>
              {users.map((u) => (
                <tr key={u.passid}>
                  <td>{u.canonical_user_id}</td>
                  <td className="pass-phones">{u.linked_phones?.length > 1 ? u.linked_phones.join(", ") : "-"}</td>
                  <td>{u.pass_name}</td>
                  <td className="pass-type-badge">{u.pass_type}</td>
                  <td>{u.daily_rate?.toFixed(2)}</td>
                  <td>{u.fare?.toFixed(0)}</td>
                  <td>{u.rides_taken}{u.num_of_trips ? `/${u.num_of_trips}` : ""}</td>
                  <td>{u.effective_end_date}</td>
                  <td>{u.days_since_expiry}</td>
                  <td>
                    <span className="urgency-pill" style={{ background: urgencyColor(u.days_remaining) }}>
                      {u.days_remaining}d
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {loaded && users.length === 0 && <p className="pass-empty">No users currently awaiting repurchase in this window.</p>}
    </div>
  );
}
