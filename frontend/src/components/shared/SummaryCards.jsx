export default function SummaryCards({ items }) {
  return (
    <div className="summary-cards">
      {items.map((item) => (
        <div key={item.label} className={`summary-card${item.className ? ` ${item.className}` : ""}`}>
          <div className="card-label">{item.label}</div>
          <div className="card-value">{item.value}</div>
        </div>
      ))}
    </div>
  );
}
