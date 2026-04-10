import { STATUS_COLORS, TYPE_CLASSES, TYPE_LABELS } from "../../constants/opsPlan";

export function RosterStatusBadge({ status }) {
  const cls = STATUS_COLORS[status] || STATUS_COLORS.active;
  return (
    <span className={`status-badge ${cls}`}>
      {status || "active"}
    </span>
  );
}

export function RosterTypeBadge({ type }) {
  const cls = TYPE_CLASSES[type] || "badge-info";
  const label = TYPE_LABELS[type] || type || "Weekday";
  return (
    <span className={`type-badge ${cls}`}>
      {label}
    </span>
  );
}

export function SmallStatusBadge({ status }) {
  const cls = STATUS_COLORS[status] || "badge-muted";
  return <span className={`status-badge-sm ${cls}`}>{status}</span>;
}

export function SourceBadge({ source }) {
  return <span className={`source-badge source-${source}`}>{source}</span>;
}
