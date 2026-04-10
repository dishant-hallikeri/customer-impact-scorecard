import { useState } from "react";
import { fetchPassSummary } from "../api/client";
import PassSummaryCards from "./PassSummaryCards";
import PassTransitionChart from "./PassTransitionChart";
import PassUserTable from "./PassUserTable";

const today = new Date().toISOString().slice(0, 10);
const weekAgo = new Date(Date.now() - 7 * 86400000).toISOString().slice(0, 10);

export default function PassSection() {
  const [startDate, setStartDate] = useState(weekAgo);
  const [endDate, setEndDate] = useState(today);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const handleApply = async () => {
    setLoading(true);
    setError(null);
    try {
      const result = await fetchPassSummary({ startDate, endDate });
      setData(result);
    } catch (err) {
      setError(err.response?.data?.detail || err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="pass-section">
      <h2>Pass Analytics</h2>
      <p className="pass-subtitle">Repurchase behavior by apportioned daily revenue</p>

      <div className="pass-date-filters">
        <label>
          Pass Expiry From
          <input type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} />
        </label>
        <label>
          Pass Expiry To
          <input type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} />
        </label>
        <button className="apply-btn" onClick={handleApply} disabled={loading}>
          {loading ? "Loading..." : "Apply"}
        </button>
      </div>

      {error && <div className="error">Error: {error}</div>}

      {data && (
        <>
          <PassSummaryCards summary={data.summary} byPassType={data.by_pass_type} />
          <PassTransitionChart transitions={data.transitions} startDate={startDate} endDate={endDate} />
          <PassUserTable startDate={startDate} endDate={endDate} />
        </>
      )}
    </div>
  );
}
