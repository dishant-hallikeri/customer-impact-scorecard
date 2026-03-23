export default function SummaryCards({ summary }) {
  if (!summary) return null;

  const cards = [
    {
      label: "On-Time %",
      value: `${(summary.avg_on_time_perc * 100).toFixed(1)}%`,
      target: "90%",
      status: summary.avg_on_time_perc >= 0.9 ? "good" : "bad",
    },
    {
      label: "Delayed %",
      value: `${(summary.avg_delayed_perc * 100).toFixed(1)}%`,
      target: "<10%",
      status: summary.avg_delayed_perc <= 0.1 ? "good" : "bad",
    },
    {
      label: "Before Time %",
      value: `${(summary.avg_before_time_perc * 100).toFixed(1)}%`,
      target: "<5%",
      status: summary.avg_before_time_perc <= 0.05 ? "good" : "warn",
    },
    {
      label: "GPS Missing %",
      value: `${(summary.avg_gps_missing_perc * 100).toFixed(1)}%`,
      target: "<5%",
      status: summary.avg_gps_missing_perc <= 0.05 ? "good" : "warn",
    },
    {
      label: "Total Bookings",
      value: summary.total_bookings.toLocaleString(),
      target: null,
      status: "neutral",
    },
  ];

  return (
    <div className="summary-cards">
      {cards.map((c) => (
        <div key={c.label} className={`summary-card ${c.status}`}>
          <div className="card-value">{c.value}</div>
          <div className="card-label">{c.label}</div>
          {c.target && <div className="card-target">Target: {c.target}</div>}
        </div>
      ))}
    </div>
  );
}
