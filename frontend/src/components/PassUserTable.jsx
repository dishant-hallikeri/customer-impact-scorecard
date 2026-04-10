import { useState } from "react";
import { fetchExpiredUsers, fetchPurchasedUsers } from "../api/client";

const LIFECYCLE_COLORS = {
  retained: "#22c55e",
  awaiting: "#f59e0b",
  churned: "#ef4444",
  churned_then_reactivated: "#ef4444",
  new: "#3b82f6",
  reactivated: "#8b5cf6",
  upgrade: "#22c55e",
  downgrade: "#ef4444",
  same: "#f97316",
};

const EXPIRED_LIFECYCLE_OPTIONS = [
  { value: "", label: "All Statuses" },
  { value: "retained", label: "Retained" },
  { value: "awaiting", label: "Awaiting" },
  { value: "churned", label: "Churned" },
];

const EXPIRED_TRANSITION_OPTIONS = [
  { value: "", label: "All Transitions" },
  { value: "upgrade", label: "Upgrade" },
  { value: "downgrade", label: "Downgrade" },
  { value: "same", label: "Same" },
];

const PURCHASED_LIFECYCLE_OPTIONS = [
  { value: "", label: "All Statuses" },
  { value: "new", label: "New" },
  { value: "retained", label: "Retained" },
  { value: "reactivated", label: "Reactivated" },
];

export default function PassUserTable({ section, startDate, endDate }) {
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(false);
  const [passTypeFilter, setPassTypeFilter] = useState("");
  const [lifecycleFilter, setLifecycleFilter] = useState("");
  const [transitionFilter, setTransitionFilter] = useState("");
  const [loaded, setLoaded] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      let res;
      if (section === "expired") {
        res = await fetchExpiredUsers({
          startDate, endDate,
          passType: passTypeFilter || undefined,
          lifecycle: lifecycleFilter || undefined,
          transitionType: transitionFilter || undefined,
        });
      } else {
        res = await fetchPurchasedUsers({
          startDate, endDate,
          passType: passTypeFilter || undefined,
          lifecycle: lifecycleFilter || undefined,
        });
      }
      setUsers(res.users || []);
      setLoaded(true);
    } finally {
      setLoading(false);
    }
  };

  const lifecycleOptions = section === "expired" ? EXPIRED_LIFECYCLE_OPTIONS : PURCHASED_LIFECYCLE_OPTIONS;

  return (
    <div className="pass-users">
      <h3>User-Level Details</h3>
      <div className="pass-user-filters">
        <select value={passTypeFilter} onChange={(e) => setPassTypeFilter(e.target.value)}>
          <option value="">All Pass Types</option>
          <option value="unlimited">Unlimited</option>
          <option value="limited">Limited</option>
        </select>
        <select value={lifecycleFilter} onChange={(e) => setLifecycleFilter(e.target.value)}>
          {lifecycleOptions.map((opt) => (
            <option key={opt.value} value={opt.value}>{opt.label}</option>
          ))}
        </select>
        {section === "expired" && (
          <select value={transitionFilter} onChange={(e) => setTransitionFilter(e.target.value)}>
            {EXPIRED_TRANSITION_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>{opt.label}</option>
            ))}
          </select>
        )}
        <button className="pass-load-btn" onClick={load} disabled={loading}>
          {loading ? "Loading..." : loaded ? "Refresh" : "Load Users"}
        </button>
      </div>

      {users.length > 0 && (
        <div className="pass-table-wrap">
          <table className="pass-table">
            <thead>
              <tr>
                <th>User ID</th>
                <th>Linked Phones</th>
                <th>Pass Name</th>
                <th>Type</th>
                <th>Daily Rate</th>
                <th>Fare</th>
                <th>Rides</th>
                <th>Eff. End</th>
                <th>Status</th>
                {section === "expired" && (
                  <>
                    <th>Transition</th>
                    <th>Next Type</th>
                    <th>Next Rate</th>
                    <th>Gap (days)</th>
                  </>
                )}
                {section === "purchased" && (
                  <>
                    <th>Prev Type</th>
                    <th>Prev Rate</th>
                    <th>Gap (days)</th>
                  </>
                )}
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
                  <td>
                    <span
                      className="pass-lifecycle-pill"
                      style={{ background: LIFECYCLE_COLORS[section === "expired" ? u.expiry_lifecycle : u.purchase_lifecycle] || "#78716c" }}
                    >
                      {section === "expired" ? u.expiry_lifecycle : u.purchase_lifecycle}
                    </span>
                  </td>
                  {section === "expired" && (
                    <>
                      <td>
                        {u.retained_transition_type ? (
                          <span className="pass-transition-pill" style={{ background: LIFECYCLE_COLORS[u.retained_transition_type] || "#78716c" }}>
                            {u.retained_transition_type}
                          </span>
                        ) : "-"}
                      </td>
                      <td className="pass-type-badge">{u.next_pass_type || "-"}</td>
                      <td>{u.next_daily_rate?.toFixed(2) || "-"}</td>
                      <td>{u.gap_to_next ?? "-"}</td>
                    </>
                  )}
                  {section === "purchased" && (
                    <>
                      <td className="pass-type-badge">{u.prev_pass_type || "-"}</td>
                      <td>{u.prev_daily_rate?.toFixed(2) || "-"}</td>
                      <td>{u.gap_from_prev ?? "-"}</td>
                    </>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {loaded && users.length === 0 && <p className="pass-empty">No users found for the selected filters.</p>}
    </div>
  );
}
