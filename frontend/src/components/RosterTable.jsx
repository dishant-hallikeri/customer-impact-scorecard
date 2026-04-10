import { useState, useEffect } from "react";
import {
  fetchRosters, fetchRosterSummary, updateRoster, deleteRoster,
  fetchBuses, fetchDrivers, exportOpsCsv, activateRoster, archiveRoster, cloneRoster,
} from "../api/client";
import RosterDetailPanel from "./RosterDetailPanel";
import { STATUS_OPTIONS, ROSTER_TYPES, PLAN_TYPES, PLAN_CLASSES } from "../constants/opsPlan";
import { formatKm, formatPct, displayValue } from "../utils/format";
import { RosterStatusBadge, RosterTypeBadge } from "./shared/StatusBadge";
import { BusSelect, DriverSelect } from "./shared/BusDriverSelect";
import SummaryCards from "./shared/SummaryCards";
import { useToast } from "./shared/Toast";
import useSortableTable from "../utils/useSortableTable";

export default function RosterTable() {
  const [rosters, setRosters] = useState([]);
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState("");
  const [rosterType, setRosterType] = useState("");
  const [planType, setPlanType] = useState("");
  const [search, setSearch] = useState("");
  const [selectedRoster, setSelectedRoster] = useState(null);
  const [buses, setBuses] = useState([]);
  const [drivers, setDrivers] = useState([]);
  const { showSuccess, showError } = useToast();

  const load = async () => {
    setLoading(true);
    try {
      const filters = {};
      if (statusFilter) filters.status = statusFilter;
      if (rosterType) filters.rosterType = rosterType;
      if (planType) filters.planType = planType;
      const [rosterData, summaryData, busData, driverData] = await Promise.all([
        fetchRosters(filters),
        fetchRosterSummary(filters),
        fetchBuses(),
        fetchDrivers(),
      ]);
      setRosters(rosterData.rosters || []);
      setSummary(summaryData);
      setBuses(busData.buses || []);
      setDrivers(driverData.drivers || []);
    } catch (err) {
      showError("Failed to load rosters");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, [statusFilter, rosterType, planType]);

  const handleDelete = async (id) => {
    if (!confirm("Delete this roster and all its trips?")) return;
    try {
      await deleteRoster(id);
      showSuccess("Roster deleted");
      load();
    } catch { showError("Failed to delete roster"); }
  };

  const handleActivate = async (id) => {
    try {
      await activateRoster(id);
      showSuccess("Roster activated");
      load();
    } catch { showError("Failed to activate roster"); }
  };

  const handleArchive = async (id) => {
    try {
      await archiveRoster(id);
      showSuccess("Roster archived");
      load();
    } catch { showError("Failed to archive roster"); }
  };

  const handleClone = async (id) => {
    try {
      await cloneRoster(id);
      showSuccess("Roster cloned");
      load();
    } catch { showError("Failed to clone roster"); }
  };

  const handleAssignBus = async (roster, busId) => {
    try {
      await updateRoster(roster.id, { ...roster, bus_id: busId || null });
      load();
    } catch { showError("Failed to assign bus"); }
  };

  const handleAssignDriver = async (roster, driverId) => {
    try {
      await updateRoster(roster.id, { ...roster, driver_id: driverId || null });
      load();
    } catch { showError("Failed to assign driver"); }
  };

  const filtered = rosters.filter((r) => {
    if (!search) return true;
    const q = search.toLowerCase();
    return (
      r.roster_number?.toLowerCase().includes(q) ||
      r.bus_number?.toLowerCase().includes(q) ||
      r.driver_name?.toLowerCase().includes(q) ||
      r.label?.toLowerCase().includes(q) ||
      r.primary_route?.toLowerCase().includes(q) ||
      (r.trips || []).some((t) => t.route_name?.toLowerCase().includes(q))
    );
  });

  const { sorted, SortHeader } = useSortableTable(
    filtered.map((r) => {
      const trips = r.trips || [];
      return {
        ...r,
        _totalKm: trips.reduce((s, t) => s + (t.total_km || 0), 0),
        _deadKm: trips.reduce((s, t) => s + (t.dead_km || 0), 0),
        _tripCount: trips.length,
        _routes: [...new Set(trips.map((t) => t.route_name).filter(Boolean))],
      };
    }),
    "roster_number",
    "asc"
  );

  if (loading) return <div className="loading">Loading rosters...</div>;

  const summaryItems = summary ? [
    { label: "Total Rosters", value: summary.total_rosters },
    { label: "Active", value: summary.active_rosters || 0, className: "card-active" },
    { label: "Buses", value: summary.buses_assigned },
    { label: "Total KM", value: formatKm(summary.total_km) },
    { label: "Dead KM %", value: formatPct(summary.dead_km, summary.total_km) },
    { label: "Trips", value: summary.total_trips },
  ] : [];

  return (
    <div className="roster-section">
      {summary && <SummaryCards items={summaryItems} />}

      {/* Controls */}
      <div className="roster-controls">
        <div className="roster-filters">
          <div className="status-pills">
            {STATUS_OPTIONS.map((s) => (
              <button
                key={s.value}
                className={`pill${statusFilter === s.value ? " active" : ""}${s.value ? ` pill-${s.value}` : ""}`}
                onClick={() => setStatusFilter(s.value)}
              >
                {s.label}
                {s.value === "active" && summary ? ` (${summary.active_rosters || 0})` : ""}
                {s.value === "draft" && summary ? ` (${summary.draft_rosters || 0})` : ""}
                {s.value === "archived" && summary ? ` (${summary.archived_rosters || 0})` : ""}
              </button>
            ))}
          </div>
          <select value={rosterType} onChange={(e) => setRosterType(e.target.value)} className="ops-select">
            {ROSTER_TYPES.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
          </select>
          <select value={planType} onChange={(e) => setPlanType(e.target.value)} className="ops-select">
            <option value="">All Plans</option>
            {PLAN_TYPES.map((p) => <option key={p} value={p}>{p}</option>)}
          </select>
        </div>
        <div className="roster-actions">
          <input
            type="text"
            className="ops-search"
            placeholder="Search roster, bus, driver, route..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <button className="btn-secondary" onClick={exportOpsCsv}>Export CSV</button>
        </div>
      </div>

      {/* Main Roster Table */}
      <div className="table-wrapper">
        <table className="data-table roster-table">
          <thead>
            <tr>
              <SortHeader column="roster_number" label="R#" />
              <SortHeader column="label" label="Label" />
              <th>Status</th>
              <th>Type</th>
              <th>Bus</th>
              <th>Driver</th>
              <SortHeader column="_tripCount" label="Trips" />
              <th>Routes</th>
              <SortHeader column="_totalKm" label="Total KM" />
              <SortHeader column="_deadKm" label="Dead KM" />
              <th>Night Halt</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {sorted.map((r) => (
              <tr key={r.id} className={`roster-row${selectedRoster?.id === r.id ? " selected" : ""}`}>
                <td
                  className="roster-num"
                  onClick={() => setSelectedRoster(r)}
                  style={{ cursor: "pointer", color: "var(--color-primary)", fontWeight: 600 }}
                >
                  {r.roster_number}
                </td>
                <td className="roster-label" title={r.label}>{displayValue(r.label)}</td>
                <td><RosterStatusBadge status={r.status} /></td>
                <td><RosterTypeBadge type={r.roster_type} /></td>
                <td>
                  <BusSelect buses={buses} value={r.bus_id} onChange={(v) => handleAssignBus(r, v)} />
                </td>
                <td>
                  <DriverSelect drivers={drivers} value={r.driver_id} onChange={(v) => handleAssignDriver(r, v)} />
                </td>
                <td>{r._tripCount}</td>
                <td className="routes-cell" title={r._routes.join(", ")}>
                  {r._routes.length > 2 ? `${r._routes.slice(0, 2).join(", ")} +${r._routes.length - 2}` : r._routes.join(", ") || "-"}
                </td>
                <td>{formatKm(r._totalKm)}</td>
                <td>{formatKm(r._deadKm)}</td>
                <td>{displayValue(r.night_halt)}</td>
                <td className="actions-cell">
                  <button className="btn-icon" onClick={() => setSelectedRoster(r)} title="View/Edit">&#9998;</button>
                  {r.status !== "active" && (
                    <button className="btn-icon btn-activate" onClick={() => handleActivate(r.id)} title="Activate">&#10003;</button>
                  )}
                  {r.status !== "archived" && (
                    <button className="btn-icon btn-archive" onClick={() => handleArchive(r.id)} title="Archive">&#9744;</button>
                  )}
                  <button className="btn-icon" onClick={() => handleClone(r.id)} title="Clone">&#10697;</button>
                  <button className="btn-icon btn-danger" onClick={() => handleDelete(r.id)} title="Delete">&times;</button>
                </td>
              </tr>
            ))}
            {sorted.length === 0 && (
              <tr><td colSpan={12} style={{ textAlign: "center", color: "var(--color-text-light)" }}>No rosters found. Import a CSV to get started.</td></tr>
            )}
          </tbody>
        </table>
      </div>
      <div className="table-footer">Showing {sorted.length} of {rosters.length} rosters</div>

      {selectedRoster && (
        <RosterDetailPanel
          roster={selectedRoster}
          buses={buses}
          drivers={drivers}
          onClose={() => setSelectedRoster(null)}
          onUpdate={load}
        />
      )}
    </div>
  );
}
