import { useState } from "react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from "recharts";
import { fetchExpiredTransitionDrilldown } from "../api/client";

const COLORS = {
  upgrade: "#22c55e",
  downgrade: "#ef4444",
  same: "#f97316",
};

export default function PassTransitionChart({ transitions, startDate, endDate }) {
  const [drilldown, setDrilldown] = useState(null);
  const [drilldownLoading, setDrilldownLoading] = useState(false);
  const [selectedRow, setSelectedRow] = useState(null);

  if (!transitions || transitions.length === 0) return null;

  const handleRowClick = async (t) => {
    const key = `${t.from_type}-${t.to_type}-${t.transition}`;
    if (selectedRow === key) {
      setDrilldown(null);
      setSelectedRow(null);
      return;
    }
    setSelectedRow(key);
    setDrilldownLoading(true);
    try {
      const res = await fetchExpiredTransitionDrilldown({
        startDate,
        endDate,
        fromType: t.from_type,
        transition: t.transition,
        toType: t.to_type,
      });
      setDrilldown(res.rows || []);
    } catch {
      setDrilldown([]);
    } finally {
      setDrilldownLoading(false);
    }
  };

  // Group by transition type for the bar chart
  const grouped = {};
  for (const t of transitions) {
    const key = `${t.from_type} → ${t.to_type}`;
    if (!grouped[key]) {
      grouped[key] = { name: key, from_type: t.from_type, to_type: t.to_type, upgrade: 0, downgrade: 0, same: 0 };
    }
    grouped[key][t.transition] = (grouped[key][t.transition] || 0) + t.count;
  }
  const chartData = Object.values(grouped);

  // Transition summary badges
  const transitionSummary = {};
  for (const t of transitions) {
    if (!transitionSummary[t.transition]) {
      transitionSummary[t.transition] = { count: 0, totalRateChange: 0, entries: 0 };
    }
    transitionSummary[t.transition].count += t.count;
    transitionSummary[t.transition].totalRateChange += t.avg_rate_change * t.count;
    transitionSummary[t.transition].entries += t.count;
  }

  return (
    <div className="pass-transitions">
      <h3>Retained Pass Transitions</h3>

      <div className="pass-transition-summary">
        {Object.entries(transitionSummary).map(([type, data]) => (
          <div key={type} className="pass-transition-badge" style={{ borderColor: COLORS[type] || "#78716c" }}>
            <span className="pass-transition-type">{type}</span>
            <span className="pass-transition-count">{data.count.toLocaleString()}</span>
            <span className="pass-transition-rate">
              avg rate change: {data.entries > 0 ? (data.totalRateChange / data.entries).toFixed(2) : 0}
            </span>
          </div>
        ))}
      </div>

      {chartData.length > 0 && (
        <ResponsiveContainer width="100%" height={300}>
          <BarChart data={chartData} margin={{ top: 10, right: 20, left: 0, bottom: 5 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e7e5e4" />
            <XAxis dataKey="name" tick={{ fontSize: 12 }} />
            <YAxis tick={{ fontSize: 12 }} />
            <Tooltip />
            <Legend />
            <Bar dataKey="upgrade" stackId="a" fill={COLORS.upgrade} name="Upgrade" />
            <Bar dataKey="same" stackId="a" fill={COLORS.same} name="Same" />
            <Bar dataKey="downgrade" stackId="a" fill={COLORS.downgrade} name="Downgrade" />
          </BarChart>
        </ResponsiveContainer>
      )}

      <p className="pass-click-hint">Click a row to see pass name breakdown</p>

      <table className="pass-table">
        <thead>
          <tr>
            <th>From</th>
            <th>To</th>
            <th>Transition</th>
            <th>Count</th>
            <th>Avg Rate Change</th>
          </tr>
        </thead>
        <tbody>
          {transitions.map((t, i) => {
            const key = `${t.from_type}-${t.to_type}-${t.transition}`;
            return (
              <tr
                key={i}
                className={`pass-row-clickable${selectedRow === key ? " pass-row-selected" : ""}`}
                onClick={() => handleRowClick(t)}
              >
                <td className="pass-type-badge">{t.from_type}</td>
                <td className="pass-type-badge">{t.to_type}</td>
                <td>
                  <span className="pass-transition-pill" style={{ background: COLORS[t.transition] || "#78716c" }}>
                    {t.transition}
                  </span>
                </td>
                <td>{t.count?.toLocaleString()}</td>
                <td style={{ color: t.avg_rate_change > 0 ? "#22c55e" : t.avg_rate_change < 0 ? "#ef4444" : "#78716c" }}>
                  {t.avg_rate_change > 0 ? "+" : ""}{t.avg_rate_change?.toFixed(2)}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>

      {drilldownLoading && <div className="loading">Loading breakdown...</div>}

      {drilldown && !drilldownLoading && (
        <div className="pass-drilldown">
          <h4>Pass Name Breakdown</h4>
          <div className="pass-table-wrap">
            <table className="pass-table">
              <thead>
                <tr>
                  <th>Previous Pass</th>
                  <th>Next Pass</th>
                  <th>Count</th>
                  <th>Avg Prev Fare</th>
                  <th>Avg Next Fare</th>
                  <th>Avg Validity (days)</th>
                  <th>Avg Trips (taken/total)</th>
                  <th>Avg Prev Daily Rate</th>
                  <th>Avg Next Daily Rate</th>
                  <th>Avg Rate Change</th>
                </tr>
              </thead>
              <tbody>
                {drilldown.map((r, i) => (
                  <tr key={i}>
                    <td>{r.pass_name}</td>
                    <td>{r.next_pass_name || "-"}</td>
                    <td>{r.count?.toLocaleString()}</td>
                    <td>{r.avg_prev_fare?.toFixed(0)}</td>
                    <td>{r.avg_next_fare?.toFixed(0) || "-"}</td>
                    <td>{r.avg_validity_days?.toFixed(0) || "-"}</td>
                    <td>{r.avg_rides_taken?.toFixed(1)}{r.avg_num_trips ? ` / ${r.avg_num_trips?.toFixed(0)}` : ""}</td>
                    <td>{r.avg_prev_daily_rate?.toFixed(2)}</td>
                    <td>{r.avg_next_daily_rate?.toFixed(2) || "-"}</td>
                    <td style={{ color: r.avg_rate_change > 0 ? "#22c55e" : r.avg_rate_change < 0 ? "#ef4444" : "#78716c" }}>
                      {r.avg_rate_change > 0 ? "+" : ""}{r.avg_rate_change?.toFixed(2)}
                    </td>
                  </tr>
                ))}
                {drilldown.length === 0 && (
                  <tr><td colSpan={10} className="pass-empty">No data</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
