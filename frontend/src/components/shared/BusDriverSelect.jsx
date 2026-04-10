export function BusSelect({ buses, value, onChange, size = "sm", showStatus = false }) {
  const cls = size === "sm" ? "ops-select-sm" : "ops-select";
  return (
    <select value={value || ""} onChange={(e) => onChange(e.target.value ? parseInt(e.target.value) : null)} className={cls}>
      <option value="">Unassigned</option>
      {buses.map((b) => (
        <option key={b.id} value={b.id}>
          {b.bus_number}{showStatus && b.status !== "Ops" ? ` (${b.status})` : ""}
        </option>
      ))}
    </select>
  );
}

export function DriverSelect({ drivers, value, onChange, size = "sm" }) {
  const cls = size === "sm" ? "ops-select-sm" : "ops-select";
  return (
    <select value={value || ""} onChange={(e) => onChange(e.target.value ? parseInt(e.target.value) : null)} className={cls}>
      <option value="">Unassigned</option>
      {drivers.map((d) => (
        <option key={d.id} value={d.id}>{d.name}</option>
      ))}
    </select>
  );
}
