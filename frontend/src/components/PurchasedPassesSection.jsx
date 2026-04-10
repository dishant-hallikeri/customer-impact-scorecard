import { useState } from "react";
import { fetchPurchasedSummary } from "../api/client";
import LifecycleSummaryCards from "./LifecycleSummaryCards";
import PassUserTable from "./PassUserTable";

export default function PurchasedPassesSection({ startDate, endDate, onDateChange }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [localStart, setLocalStart] = useState(startDate);
  const [localEnd, setLocalEnd] = useState(endDate);

  if (startDate !== localStart && !data) setLocalStart(startDate);
  if (endDate !== localEnd && !data) setLocalEnd(endDate);

  const handleApply = async () => {
    setLoading(true);
    setError(null);
    onDateChange?.(localStart, localEnd);
    try {
      const result = await fetchPurchasedSummary({ startDate: localStart, endDate: localEnd });
      setData(result);
    } catch (err) {
      setError(err.response?.data?.detail || err.message);
    } finally {
      setLoading(false);
    }
  };

  const summary = data?.summary;
  const items = summary ? [
    { key: "new", label: "New Users", count: summary.new.count, pct: summary.new.pct },
    { key: "retained", label: "Retained", count: summary.retained.count, pct: summary.retained.pct },
    { key: "reactivated", label: "Reactivated", count: summary.reactivated.count, pct: summary.reactivated.pct },
  ] : [];

  const passTypeColumns = [
    { key: "new", label: "New" },
    { key: "retained", label: "Retained" },
    { key: "reactivated", label: "Reactivated" },
  ];

  return (
    <div className="lifecycle-section">
      <div className="pass-date-filters">
        <label>
          Purchase From
          <input type="date" value={localStart} onChange={(e) => setLocalStart(e.target.value)} />
        </label>
        <label>
          Purchase To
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
            total={summary.total_purchased}
            totalLabel="Purchased Passes"
            items={items}
            byPassType={data.by_pass_type}
            passTypeColumns={passTypeColumns}
          />
          <PassUserTable section="purchased" startDate={localStart} endDate={localEnd} />
        </>
      )}
    </div>
  );
}
