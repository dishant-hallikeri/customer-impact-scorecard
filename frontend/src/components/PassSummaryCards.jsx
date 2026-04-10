export default function PassSummaryCards({ summary, byPassType }) {
  if (!summary) return null;

  return (
    <div className="pass-summary">
      <div className="pass-kpi-row">
        <div className="pass-kpi-card">
          <span className="pass-kpi-value">{summary.total_expiring_passes?.toLocaleString()}</span>
          <span className="pass-kpi-label">Expiring Passes</span>
        </div>
        <div className="pass-kpi-card">
          <span className="pass-kpi-value">{summary.repurchase_rate}%</span>
          <span className="pass-kpi-label">Repurchase Rate</span>
        </div>
        <div className="pass-kpi-card">
          <span className="pass-kpi-value">{summary.churn_rate}%</span>
          <span className="pass-kpi-label">Churn Rate</span>
        </div>
        <div className="pass-kpi-card">
          <span className="pass-kpi-value">{summary.avg_daily_rate}</span>
          <span className="pass-kpi-label">Avg Daily Rate</span>
        </div>
        <div className="pass-kpi-card">
          <span className="pass-kpi-value">{summary.avg_repurchase_gap_days}d</span>
          <span className="pass-kpi-label">Avg Repurchase Gap</span>
        </div>
      </div>

      {byPassType && byPassType.length > 0 && (
        <div className="pass-type-breakdown">
          <h3>By Pass Type</h3>
          <table className="pass-table">
            <thead>
              <tr>
                <th>Type</th>
                <th>Count</th>
                <th>Repurchase Rate</th>
                <th>Avg Daily Rate</th>
              </tr>
            </thead>
            <tbody>
              {byPassType.map((row) => (
                <tr key={row.pass_type}>
                  <td className="pass-type-badge">{row.pass_type}</td>
                  <td>{row.count?.toLocaleString()}</td>
                  <td>{row.repurchase_rate}%</td>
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
