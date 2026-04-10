import { useState, useEffect } from "react";
import { fetchRouteBreakdown, fetchRouteRosters } from "../api/client";
import { ROSTER_TYPES } from "../constants/opsPlan";
import { formatKm } from "../utils/format";
import { SmallStatusBadge } from "./shared/StatusBadge";
import SummaryCards from "./shared/SummaryCards";
import { useToast } from "./shared/Toast";
import useSortableTable from "../utils/useSortableTable";

export default function RouteBreakdownView() {
  const [routes, setRoutes] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [rosterType, setRosterType] = useState("");
  const [expanded, setExpanded] = useState(null);
  const [expandedRosters, setExpandedRosters] = useState([]);
  const [expandLoading, setExpandLoading] = useState(false);
  const { showError } = useToast();

  const load = async () => {
    setLoading(true);
    try {
      const data = await fetchRouteBreakdown({ rosterType, search });
      setRoutes(data.routes || []);
    } catch {
      showError("Failed to load routes");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, [rosterType]);

  const filtered = routes.filter((r) => {
    if (!search) return true;
    return (r.route_name || "").toLowerCase().includes(search.toLowerCase());
  });

  const { sorted, SortHeader } = useSortableTable(filtered, "route_name", "asc");

  const handleExpand = async (routeName) => {
    if (expanded === routeName) {
      setExpanded(null);
      setExpandedRosters([]);
      return;
    }
    setExpanded(routeName);
    setExpandLoading(true);
    try {
      const data = await fetchRouteRosters(routeName);
      setExpandedRosters(data.rosters || []);
    } catch {
      showError("Failed to load route rosters");
      setExpandedRosters([]);
    } finally {
      setExpandLoading(false);
    }
  };

  const totalKm = filtered.reduce((s, r) => s + (r.total_km || 0), 0);
  const totalTrips = filtered.reduce((s, r) => s + (r.total_trips || 0), 0);
  const totalRosters = filtered.reduce((s, r) => s + (r.roster_count || 0), 0);

  if (loading) return <div className="loading">Loading routes...</div>;

  return (
    <div className="route-breakdown">
      <SummaryCards items={[
        { label: "Routes", value: filtered.length },
        { label: "Rosters", value: totalRosters },
        { label: "Total Trips", value: totalTrips },
        { label: "Total KM", value: formatKm(totalKm) },
      ]} />

      {/* Controls */}
      <div className="roster-controls">
        <div className="roster-filters">
          <input
            type="text"
            className="ops-search"
            placeholder="Search route name..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <select value={rosterType} onChange={(e) => setRosterType(e.target.value)} className="ops-select">
            {ROSTER_TYPES.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
          </select>
        </div>
      </div>

      {/* Route Table */}
      <div className="table-wrapper">
        <table className="data-table route-table">
          <thead>
            <tr>
              <th></th>
              <SortHeader column="route_name" label="Route Name" />
              <SortHeader column="roster_count" label="Rosters" />
              <SortHeader column="bus_count" label="Buses" />
              <SortHeader column="total_trips" label="Total Trips" />
              <SortHeader column="total_km" label="Total KM" />
              <SortHeader column="running_km" label="Running KM" />
              <SortHeader column="dead_km" label="Dead KM" />
            </tr>
          </thead>
          <tbody>
            {sorted.map((route) => (
              <>
                <tr
                  key={route.route_name}
                  className={`route-row${expanded === route.route_name ? " expanded" : ""}`}
                  onClick={() => handleExpand(route.route_name)}
                  style={{ cursor: "pointer" }}
                >
                  <td className="expand-icon">{expanded === route.route_name ? "\u25BC" : "\u25B6"}</td>
                  <td className="route-name-cell">{route.route_name}</td>
                  <td>{route.roster_count}</td>
                  <td>{route.bus_count}</td>
                  <td>{route.total_trips}</td>
                  <td>{formatKm(route.total_km)}</td>
                  <td>{formatKm(route.running_km)}</td>
                  <td>{formatKm(route.dead_km)}</td>
                </tr>
                {expanded === route.route_name && (
                  <tr key={`${route.route_name}-detail`} className="route-detail-row">
                    <td colSpan={8}>
                      {expandLoading ? (
                        <div className="loading-sm">Loading rosters...</div>
                      ) : expandedRosters.length === 0 ? (
                        <div className="no-data-sm">No rosters for this route</div>
                      ) : (
                        <table className="data-table nested-table">
                          <thead>
                            <tr>
                              <th>R#</th>
                              <th>Status</th>
                              <th>Type</th>
                              <th>Bus</th>
                              <th>Driver</th>
                              <th>Trips</th>
                              <th>Total KM</th>
                              <th>First Trip</th>
                              <th>Last Trip</th>
                            </tr>
                          </thead>
                          <tbody>
                            {expandedRosters.map((r) => (
                              <tr key={r.id}>
                                <td style={{ color: "var(--color-primary)", fontWeight: 600 }}>{r.roster_number}</td>
                                <td><SmallStatusBadge status={r.status} /></td>
                                <td>{r.roster_type}</td>
                                <td>{r.bus_number || "-"}</td>
                                <td>{r.driver_name || "-"}</td>
                                <td>{r.trip_count}</td>
                                <td>{formatKm(r.total_km)}</td>
                                <td>{r.first_start || "-"}</td>
                                <td>{r.last_end || "-"}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      )}
                    </td>
                  </tr>
                )}
              </>
            ))}
            {sorted.length === 0 && (
              <tr><td colSpan={8} style={{ textAlign: "center", color: "var(--color-text-light)" }}>No routes found</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
