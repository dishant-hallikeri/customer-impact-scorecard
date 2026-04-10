import { useState } from "react";
import { fetchExpiredSummary } from "../api/client";
import LifecycleSummaryCards from "./LifecycleSummaryCards";
import PassTransitionChart from "./PassTransitionChart";
import PassUserTable from "./PassUserTable";

export default function ExpiredPassesSection({ startDate, endDate, onDateChange }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [localStart, setLocalStart] = useState(startDate);
  const [localEnd, setLocalEnd] = useState(endDate);

  // Sync from parent when dates change externally
  if (startDate !== localStart && !data) setLocalStart(startDate);
  if (endDate !== localEnd && !data) setLocalEnd(endDate);

  const handleApply = async () => {
    setLoading(true);
    setError(null);
    onDateChange?.(localStart, localEnd);
    try {
      const result = await fetchExpiredSummary({ startDate: localStart, endDate: localEnd });
      setData(result);
    } catch (err) {
      setError(err.response?.data?.detail || err.message);
    } finally {
      setLoading(false);
    }
  };

  const summary = data?.summary;
  const items = summary ? [
    { key: "retained", label: "Retained", count: summary.retained.count, pct: summary.retained.pct },
    { key: "awaiting", label: "Awaiting", count: summary.awaiting.count, pct: summary.awaiting.pct },
    { key: "churned", label: "Churned", count: summary.churned.count, pct: summary.churned.pct },
  ] : [];

  const passTypeColumns = [
    { key: "retained", label: "Retained" },
    { key: "awaiting", label: "Awaiting" },
    { key: "churned", label: "Churned" },
  ];

  return (
    <div className="lifecycle-section">
      <div className="pass-date-filters">
        <label>
          Effective End From
          <input type="date" value={localStart} onChange={(e) => setLocalStart(e.target.value)} />
        </label>
        <label>
          Effective End To
          <input type="date" value={localEnd} onChange={(e) => setLocalEnd(e.target.value)} />
        </label>
        <button className="apply-btn" onClick={handleApply} disabled={loading}>
          {loading ? "Loading..." : "Apply"}
        </button>
      </div>

      {error && <div className="error">Error: {error}</div>}

      {data && (
        <>
          <LifecycleSummaryCards
            total={summary.total_expired}
            totalLabel="Expired Passes"
            items={items}
            byPassType={data.by_pass_type}
            passTypeColumns={passTypeColumns}
          />
          <PassTransitionChart transitions={data.transitions} startDate={localStart} endDate={localEnd} />
          <PassUserTable section="expired" startDate={localStart} endDate={localEnd} />
        </>
      )}
    </div>
  );
}
