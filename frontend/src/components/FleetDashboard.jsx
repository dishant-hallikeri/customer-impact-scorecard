import { useState, useEffect } from "react";
import { fetchBusDashboard, fetchBuses, updateBus, deleteBus } from "../api/client";
import BusDetailModal from "./BusDetailModal";
import { BUS_STATUS_CLASSES, BUS_STATUS_OPTIONS } from "../constants/opsPlan";
import SummaryCards from "./shared/SummaryCards";
import { useToast } from "./shared/Toast";
import useSortableTable from "../utils/useSortableTable";
import { displayValue } from "../utils/format";

export default function FleetDashboard() {
  const [dashboard, setDashboard] = useState(null);
  const [buses, setBuses] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [selectedBus, setSelectedBus] = useState(null);
  const [showAdd, setShowAdd] = useState(false);
  const { showSuccess, showError } = useToast();

  const load = async () => {
    setLoading(true);
    try {
      const [dash, busData] = await Promise.all([fetchBusDashboard(), fetchBuses()]);
      setDashboard(dash);
      setBuses(busData.buses || []);
    } catch {
      showError("Failed to load fleet data");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const handleStatusChange = async (bus, newStatus) => {
    try {
      await updateBus(bus.id, { ...bus, status: newStatus });
      showSuccess(`Bus ${bus.bus_number} → ${newStatus}`);
      load();
    } catch { showError("Failed to update bus status"); }
  };

  const handleDelete = async (id) => {
    if (!confirm("Delete this bus?")) return;
    try {
      await deleteBus(id);
      showSuccess("Bus deleted");
      load();
    } catch { showError("Failed to delete bus"); }
  };

  const filteredBuses = buses.filter((b) => {
    if (search && !b.bus_number.toLowerCase().includes(search.toLowerCase()) &&
        !(b.operator || "").toLowerCase().includes(search.toLowerCase())) return false;
    if (statusFilter && b.status !== statusFilter) return false;
    if (typeFilter && b.bus_type !== typeFilter) return false;
    return true;
  });

  const { sorted, SortHeader } = useSortableTable(filteredBuses, "bus_number", "asc");
  const uniqueTypes = [...new Set(buses.map((b) => b.bus_type).filter(Boolean))];

  if (loading) return <div className="loading">Loading fleet data...</div>;

  const s = dashboard?.summary || {};

  const summaryItems = [
    { label: "Total Buses", value: s.total || 0 },
    { label: "In Ops", value: s.ops || 0 },
    { label: "Maintenance", value: s.maintenance || 0 },
    { label: "Breakdown", value: s.breakdown || 0 },
    { label: "Held Up", value: s.held_up || 0 },
  ];

  return (
    <div className="fleet-dashboard">
      <SummaryCards items={summaryItems} />

      {/* Distribution by type and operator */}
      <div className="fleet-distributions">
        <div className="fleet-dist-card">
          <h4>By Type</h4>
          <div className="dist-bars">
            {(dashboard?.by_type || []).map((t) => (
              <div key={t.bus_type} className="dist-row">
                <span className="dist-label">{t.bus_type || "Unknown"}</span>
                <div className="dist-bar-bg">
                  <div className="dist-bar-fill" style={{ width: `${(t.count / (s.total || 1)) * 100}%` }} />
                </div>
                <span className="dist-count">{t.count}</span>
              </div>
            ))}
          </div>
        </div>
        <div className="fleet-dist-card">
          <h4>By Operator</h4>
          <div className="dist-bars">
            {(dashboard?.by_operator || []).map((o) => (
              <div key={o.operator} className="dist-row">
                <span className="dist-label">{o.operator || "Unknown"}</span>
                <div className="dist-bar-bg">
                  <div className="dist-bar-fill" style={{ width: `${(o.count / (s.total || 1)) * 100}%` }} />
                </div>
                <span className="dist-count">{o.count}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Bus Table */}
      <div className="fleet-table-section">
        <div className="fleet-table-controls">
          <input
            type="text"
            className="ops-search"
            placeholder="Search bus number or operator..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="ops-select">
            <option value="">All Status</option>
            {BUS_STATUS_OPTIONS.map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
          <select value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)} className="ops-select">
            <option value="">All Types</option>
            {uniqueTypes.map((t) => <option key={t} value={t}>{t}</option>)}
          </select>
          <button className="btn-primary" onClick={() => setShowAdd(true)}>+ Add Bus</button>
        </div>

        <div className="table-wrapper">
          <table className="data-table">
            <thead>
              <tr>
                <SortHeader column="bus_number" label="Bus No." />
                <SortHeader column="bus_type" label="Type" />
                <SortHeader column="operator" label="Operator" />
                <th>Status</th>
                <th>Night Halt</th>
                <th>Charging</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {sorted.map((bus) => (
                <tr key={bus.id}>
                  <td className="bus-number-cell" onClick={() => setSelectedBus(bus)} style={{ cursor: "pointer", color: "var(--color-primary)" }}>
                    {bus.bus_number}
                  </td>
                  <td>{bus.bus_type}</td>
                  <td>{bus.operator}</td>
                  <td>
                    <select
                      value={bus.status}
                      onChange={(e) => handleStatusChange(bus, e.target.value)}
                      className={`status-select ${BUS_STATUS_CLASSES[bus.status] || ""}`}
                    >
                      {BUS_STATUS_OPTIONS.map((s) => <option key={s} value={s}>{s}</option>)}
                    </select>
                  </td>
                  <td>{displayValue(bus.night_halt)}</td>
                  <td>{displayValue(bus.charging_location)}</td>
                  <td>
                    <button className="btn-icon" onClick={() => setSelectedBus(bus)} title="View details">&#9776;</button>
                    <button className="btn-icon btn-danger" onClick={() => handleDelete(bus.id)} title="Delete">&times;</button>
                  </td>
                </tr>
              ))}
              {sorted.length === 0 && (
                <tr><td colSpan={7} style={{ textAlign: "center", color: "var(--color-text-light)" }}>No buses found</td></tr>
              )}
            </tbody>
          </table>
        </div>
        <div className="table-footer">Showing {sorted.length} of {buses.length} buses</div>
      </div>

      {selectedBus && (
        <BusDetailModal
          bus={selectedBus}
          onClose={() => setSelectedBus(null)}
          onUpdate={() => { setSelectedBus(null); load(); }}
        />
      )}

      {showAdd && (
        <BusDetailModal
          bus={null}
          onClose={() => setShowAdd(false)}
          onUpdate={() => { setShowAdd(false); load(); }}
        />
      )}
    </div>
  );
}
