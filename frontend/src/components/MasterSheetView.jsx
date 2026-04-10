import { useState, useEffect } from "react";
import { fetchMasterSheet, generateMasterSheet, updateAssignment, fetchBuses, fetchDrivers } from "../api/client";
import { DAY_TYPE_LABELS, DAY_TYPE_CLASSES, STATUS_OPTIONS, ROSTER_TYPES, PLAN_TYPES } from "../constants/opsPlan";
import { formatKm, formatPct, displayValue, todayStr } from "../utils/format";
import { RosterStatusBadge, RosterTypeBadge } from "./shared/StatusBadge";
import { BusSelect, DriverSelect } from "./shared/BusDriverSelect";
import SummaryCards from "./shared/SummaryCards";
import { useToast } from "./shared/Toast";
import useSortableTable from "../utils/useSortableTable";

export default function MasterSheetView() {
  const [targetDate, setTargetDate] = useState(todayStr());
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [buses, setBuses] = useState([]);
  const [drivers, setDrivers] = useState([]);
  const [search, setSearch] = useState("");
  const [planType, setPlanType] = useState("");
  const { showSuccess, showError } = useToast();

  const load = async () => {
    setLoading(true);
    try {
      const [sheetData, busData, driverData] = await Promise.all([
        fetchMasterSheet(targetDate),
        fetchBuses(),
        fetchDrivers({ status: "active" }),
      ]);
      setBuses(busData.buses || []);
      setDrivers(driverData.drivers || []);

      // Auto-generate if no assignments exist for this date
      if (!sheetData.assignments || sheetData.assignments.length === 0) {
        try {
          const result = await generateMasterSheet(targetDate);
          if (result.generated > 0) {
            const refreshed = await fetchMasterSheet(targetDate);
            setData(refreshed);
            showSuccess(`Auto-generated ${result.generated} assignments`);
            return;
          }
        } catch { /* silent — user can manually generate */ }
      }
      setData(sheetData);
    } catch {
      showError("Failed to load master sheet");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, [targetDate]);

  const handleGenerate = async () => {
    setGenerating(true);
    try {
      const result = await generateMasterSheet(targetDate);
      showSuccess(`Generated ${result.generated} assignments`);
      await load();
    } catch (err) {
      showError("Failed to generate: " + (err.response?.data?.detail || err.message));
    } finally {
      setGenerating(false);
    }
  };

  const handleSwapBus = async (assignmentId, busId) => {
    try {
      await updateAssignment(assignmentId, { bus_id: busId || null });
      load();
    } catch { showError("Failed to swap bus"); }
  };

  const handleSwapDriver = async (assignmentId, driverId) => {
    try {
      await updateAssignment(assignmentId, { driver_id: driverId || null });
      load();
    } catch { showError("Failed to swap driver"); }
  };

  const handleExport = () => {
    if (!data?.assignments?.length) return;
    const headers = ["R#", "Label", "Type", "Bus", "Driver", "Route", "Trips", "Total KM", "Dead KM", "Night Halt", "Shift", "Source"];
    const rows = data.assignments.map((a) => [
      a.roster_number, a.label || "", a.roster_type || "",
      a.bus_number || "", a.driver_name || "",
      a.primary_route || "", a.trip_count || 0,
      Math.round(a.total_km || 0), Math.round(a.dead_km || 0),
      a.night_halt || "", a.shift || "", a.source || "",
    ]);
    const csv = [headers, ...rows].map((r) => r.map((c) => `"${c}"`).join(",")).join("\n");
    const blob = new Blob([csv], { type: "text/csv" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `master_sheet_${targetDate}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const dayType = data?.day_type || "weekday";
  const assignments = data?.assignments || [];
  const summary = data?.summary || {};

  // Filter assignments
  const filtered = assignments.filter((a) => {
    if (planType && a.plan_type !== planType) return false;
    if (search) {
      const q = search.toLowerCase();
      return (
        a.roster_number?.toLowerCase().includes(q) ||
        a.bus_number?.toLowerCase().includes(q) ||
        a.driver_name?.toLowerCase().includes(q) ||
        a.label?.toLowerCase().includes(q) ||
        a.primary_route?.toLowerCase().includes(q) ||
        (a.routes || []).some((r) => r.toLowerCase().includes(q))
      );
    }
    return true;
  });

  const { sorted, SortHeader } = useSortableTable(filtered, "roster_number", "asc");

  if (loading) return <div className="loading">Loading master sheet...</div>;

  const totalKm = assignments.reduce((s, a) => s + (a.total_km || 0), 0);
  const totalDeadKm = assignments.reduce((s, a) => s + (a.dead_km || 0), 0);

  const summaryItems = [
    { label: "Rosters", value: summary.total_assignments || 0 },
    { label: "Buses Deployed", value: summary.buses_deployed || 0 },
    { label: "Drivers Assigned", value: summary.drivers_assigned || 0 },
    { label: "Total KM", value: formatKm(totalKm) },
    { label: "Dead KM %", value: formatPct(totalDeadKm, totalKm) },
  ];
  if ((summary.buses_unavailable || 0) > 0)
    summaryItems.push({ label: "Buses Unavailable", value: summary.buses_unavailable, className: "card-alert" });
  if ((summary.unassigned_drivers || 0) > 0)
    summaryItems.push({ label: "No Driver", value: summary.unassigned_drivers, className: "card-warning" });

  return (
    <div className="master-sheet">
      {/* Header */}
      <div className="ms-header">
        <div className="ms-date-row">
          <input
            type="date"
            value={targetDate}
            onChange={(e) => setTargetDate(e.target.value)}
            className="ms-date-picker"
          />
          <span
            className={`day-type-badge ${DAY_TYPE_CLASSES[dayType] || "badge-muted"}`}
          >
            {DAY_TYPE_LABELS[dayType] || dayType}
          </span>
        </div>
        <div className="ms-actions">
          <button
            className="btn-primary"
            onClick={handleGenerate}
            disabled={generating}
          >
            {generating ? "Generating..." : "Generate Plan"}
          </button>
          <button className="btn-secondary" onClick={handleExport} disabled={!assignments.length}>
            Export CSV
          </button>
        </div>
      </div>

      <SummaryCards items={summaryItems} />

      {/* Controls — same pattern as RosterTable */}
      <div className="roster-controls">
        <div className="roster-filters">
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
        </div>
      </div>

      {/* Table — mirrors RosterTable layout */}
      {assignments.length === 0 ? (
        <div className="ms-empty">
          <p>No assignments for {targetDate}.</p>
          <p>Click "Generate Plan" to auto-assign active rosters for this day.</p>
        </div>
      ) : (
        <>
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
                  <SortHeader column="trip_count" label="Trips" />
                  <th>Routes</th>
                  <SortHeader column="total_km" label="Total KM" />
                  <SortHeader column="dead_km" label="Dead KM" />
                  <th>Night Halt</th>
                  <th>Source</th>
                </tr>
              </thead>
              <tbody>
                {sorted.map((a) => {
                  const isBusUnavail = ["Maintenance", "Breakdown"].includes(a.bus_status);
                  const noDriver = !a.driver_id;
                  const rowClass = isBusUnavail ? "ms-row-alert" : noDriver ? "ms-row-warning" : "";
                  const routes = a.routes || [];

                  return (
                    <tr key={a.id} className={rowClass}>
                      <td style={{ color: "var(--color-primary)", fontWeight: 600 }}>{a.roster_number}</td>
                      <td className="roster-label" title={a.label}>{displayValue(a.label)}</td>
                      <td><RosterStatusBadge status={a.roster_status} /></td>
                      <td><RosterTypeBadge type={a.roster_type} /></td>
                      <td>
                        <BusSelect
                          buses={buses}
                          value={a.bus_id}
                          onChange={(v) => handleSwapBus(a.id, v)}
                          showStatus
                        />
                      </td>
                      <td>
                        <DriverSelect
                          drivers={drivers}
                          value={a.driver_id}
                          onChange={(v) => handleSwapDriver(a.id, v)}
                        />
                      </td>
                      <td>{a.trip_count || 0}</td>
                      <td className="routes-cell" title={routes.join(", ")}>
                        {routes.length > 2 ? `${routes.slice(0, 2).join(", ")} +${routes.length - 2}` : routes.join(", ") || "-"}
                      </td>
                      <td>{formatKm(a.total_km)}</td>
                      <td>{formatKm(a.dead_km)}</td>
                      <td>{displayValue(a.night_halt)}</td>
                      <td><span className={`source-badge source-${a.source}`}>{a.source}</span></td>
                    </tr>
                  );
                })}
                {sorted.length === 0 && (
                  <tr><td colSpan={12} style={{ textAlign: "center", color: "var(--color-text-light)" }}>No assignments match filters</td></tr>
                )}
              </tbody>
            </table>
          </div>
          <div className="table-footer">Showing {sorted.length} of {assignments.length} assignments</div>
        </>
      )}
    </div>
  );
}
