const LIFECYCLE_COLORS = {
  retained: "#22c55e",
  awaiting: "#f59e0b",
  churned: "#ef4444",
  new: "#3b82f6",
  reactivated: "#8b5cf6",
};

export default function LifecycleSummaryCards({ title, total, totalLabel, items, byPassType, passTypeColumns }) {
  if (!total && total !== 0) return null;

  return (
    <div className="pass-summary">
      <div className="pass-kpi-row">
        <div className="pass-kpi-card">
          <span className="pass-kpi-value">{total.toLocaleString()}</span>
          <span className="pass-kpi-label">{totalLabel}</span>
        </div>
        {items.map((item) => (
          <div key={item.label} className="pass-kpi-card" style={{ borderTop: `3px solid ${LIFECYCLE_COLORS[item.key] || "#78716c"}` }}>
            <span className="pass-kpi-value">{item.count.toLocaleString()}</span>
            <span className="pass-kpi-pct">{item.pct}%</span>
            <span className="pass-kpi-label">{item.label}</span>
          </div>
        ))}
      </div>

      {byPassType && byPassType.length > 0 && (
        <div className="pass-type-breakdown">
          <h3>By Pass Type</h3>
          <table className="pass-table">
            <thead>
              <tr>
                <th>Type</th>
                <th>Total</th>
                {passTypeColumns.map((col) => (
                  <th key={col.key}>{col.label}</th>
                ))}
                <th>Avg Daily Rate</th>
              </tr>
            </thead>
            <tbody>
              {byPassType.map((row) => (
                <tr key={row.pass_type}>
                  <td className="pass-type-badge">{row.pass_type}</td>
                  <td>{row.total?.toLocaleString()}</td>
                  {passTypeColumns.map((col) => (
                    <td key={col.key}>{row[col.key]?.toLocaleString()}</td>
                  ))}
                  <td>{row.avg_daily_rate}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
