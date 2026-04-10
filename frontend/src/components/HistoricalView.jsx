import { useState, useEffect } from "react";
import { fetchHistoricalDates, fetchHistoricalPlan, fetchHistoricalSummary } from "../api/client";
import { formatKm, formatPct, displayValue } from "../utils/format";
import SummaryCards from "./shared/SummaryCards";
import { useToast } from "./shared/Toast";
import useSortableTable from "../utils/useSortableTable";

export default function HistoricalView() {
  const [dates, setDates] = useState([]);
  const [selectedDate, setSelectedDate] = useState(null);
  const [plan, setPlan] = useState(null);
  const [dailySummary, setDailySummary] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadingPlan, setLoadingPlan] = useState(false);
  const [search, setSearch] = useState("");
  const [planFilter, setPlanFilter] = useState("");
  const [view, setView] = useState("daily"); // "daily" | "timeline"
  const { showError } = useToast();

  useEffect(() => {
    (async () => {
      try {
        const [dateData, summaryData] = await Promise.all([
          fetchHistoricalDates(),
          fetchHistoricalSummary(),
        ]);
        setDates(dateData.dates || []);
        setDailySummary(summaryData.daily_summary || []);
        if (dateData.dates?.length > 0) {
          setSelectedDate(dateData.dates[dateData.dates.length - 1].plan_date);
        }
      } catch {
        showError("Failed to load historical data");
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  useEffect(() => {
    if (!selectedDate) return;
    (async () => {
      setLoadingPlan(true);
      try {
        const data = await fetchHistoricalPlan(selectedDate);
        setPlan(data);
      } catch {
        showError("Failed to load plan for " + selectedDate);
      } finally {
        setLoadingPlan(false);
      }
    })();
  }, [selectedDate]);

  if (loading) return <div className="loading">Loading historical data...</div>;
  if (dates.length === 0) return (
    <div className="ms-empty">
      <p>No historical data imported yet.</p>
      <p>Upload an Ops Plan xlsx file via the Import button.</p>
    </div>
  );

  const rosters = plan?.rosters || [];
  const summary = plan?.summary || {};
  const dayName = plan?.day_name || "";

  // Flatten rosters for table display
  const rosterRows = rosters.map((r) => ({
    ...r,
    trip_count: r.trips?.length || 0,
    total_km: r.trips?.reduce((s, t) => s + (t.total_km || 0), 0) || 0,
    dead_km: r.trips?.reduce((s, t) => s + (t.dead_km || 0), 0) || 0,
    running_km: r.trips?.reduce((s, t) => s + (t.km_running || 0), 0) || 0,
    routes: [...new Set(r.trips?.map((t) => t.route_name).filter(Boolean) || [])],
    first_trip: r.trips?.[0]?.start_time || null,
    last_trip: r.trips?.[r.trips.length - 1]?.end_time || null,
  }));

  const filtered = rosterRows.filter((r) => {
    if (planFilter && r.plan_type !== planFilter) return false;
    if (search) {
      const q = search.toLowerCase();
      return (
        r.roster_number?.toLowerCase().includes(q) ||
        r.bus_number?.toLowerCase().includes(q) ||
        r.driver_name?.toLowerCase().includes(q) ||
        r.primary_route_tag?.toLowerCase().includes(q) ||
        r.routes.some((rt) => rt.toLowerCase().includes(q))
      );
    }
    return true;
  });

  const planTypes = [...new Set(rosterRows.map((r) => r.plan_type).filter(Boolean))];

  const summaryItems = [
    { label: "Rosters", value: summary.total_rosters || 0 },
    { label: "Buses", value: summary.buses_deployed || 0 },
    { label: "Drivers", value: summary.drivers_assigned || 0 },
    { label: "Trips", value: summary.total_trips || 0 },
    { label: "Total KM", value: formatKm(summary.total_km) },
    { label: "Dead KM %", value: formatPct(summary.dead_km, summary.total_km) },
  ];

  return (
    <div className="historical-view">
      {/* View toggle */}
      <div className="hist-view-toggle">
        <button className={`tab${view === "daily" ? " active" : ""}`} onClick={() => setView("daily")}>Daily View</button>
        <button className={`tab${view === "timeline" ? " active" : ""}`} onClick={() => setView("timeline")}>Timeline</button>
      </div>

      {view === "timeline" ? (
        <TimelineView data={dailySummary} dates={dates} onSelectDate={(d) => { setSelectedDate(d); setView("daily"); }} />
      ) : (
        <DailyView
          dates={dates}
          selectedDate={selectedDate}
          setSelectedDate={setSelectedDate}
          dayName={dayName}
          summaryItems={summaryItems}
          filtered={filtered}
          rosterRows={rosterRows}
          planFilter={planFilter}
          setPlanFilter={setPlanFilter}
          planTypes={planTypes}
          search={search}
          setSearch={setSearch}
          loadingPlan={loadingPlan}
        />
      )}
    </div>
  );
}

function DailyView({ dates, selectedDate, setSelectedDate, dayName, summaryItems, filtered, rosterRows, planFilter, setPlanFilter, planTypes, search, setSearch, loadingPlan }) {
  const { sorted, SortHeader } = useSortableTable(filtered, "roster_number", "asc");
  const [expandedRoster, setExpandedRoster] = useState(null);

  const dateInfo = dates.find((d) => d.plan_date === selectedDate);
  const dayLabel = dateInfo?.source_sheet || dayName;

  // Navigate between dates
  const dateIdx = dates.findIndex((d) => d.plan_date === selectedDate);
  const prevDate = dateIdx > 0 ? dates[dateIdx - 1].plan_date : null;
  const nextDate = dateIdx < dates.length - 1 ? dates[dateIdx + 1].plan_date : null;

  return (
    <>
      {/* Date navigation */}
      <div className="hist-date-nav">
        <button className="btn-icon" onClick={() => setSelectedDate(prevDate)} disabled={!prevDate}>&#9664;</button>
        <select
          value={selectedDate || ""}
          onChange={(e) => setSelectedDate(e.target.value)}
          className="ops-select"
        >
          {dates.map((d) => (
            <option key={d.plan_date} value={d.plan_date}>
              {d.source_sheet} — {d.roster_count} rosters, {d.bus_count} buses
            </option>
          ))}
        </select>
        <button className="btn-icon" onClick={() => setSelectedDate(nextDate)} disabled={!nextDate}>&#9654;</button>
        <span className="hist-date-label">{dayLabel}</span>
      </div>

      <SummaryCards items={summaryItems} />

      {loadingPlan ? (
        <div className="loading">Loading plan...</div>
      ) : (
        <>
          {/* Filters */}
          <div className="roster-controls">
            <div className="roster-filters">
              <select value={planFilter} onChange={(e) => setPlanFilter(e.target.value)} className="ops-select">
                <option value="">All Plans</option>
                {planTypes.map((p) => <option key={p} value={p}>{p}</option>)}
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

          {/* Table */}
          <div className="table-wrapper">
            <table className="data-table roster-table">
              <thead>
                <tr>
                  <SortHeader column="roster_number" label="R#" />
                  <th>Plan</th>
                  <th>Type</th>
                  <SortHeader column="bus_number" label="Bus" />
                  <SortHeader column="driver_name" label="Driver" />
                  <th>Operator</th>
                  <SortHeader column="trip_count" label="Trips" />
                  <th>Routes</th>
                  <SortHeader column="total_km" label="Total KM" />
                  <SortHeader column="dead_km" label="Dead KM" />
                  <th>Shift</th>
                  <th>Night Halt</th>
                </tr>
              </thead>
              <tbody>
                {sorted.map((r) => {
                  const isNonOps = r.plan_type === "Non Ops";
                  const noDriver = !r.driver_name;
                  const noBus = !r.bus_number;
                  const rowClass = isNonOps ? "hist-row-nonops" : (noBus || noDriver) ? "ms-row-warning" : "";
                  const routes = r.routes || [];

                  return (
                    <>
                      <tr
                        key={r.roster_number}
                        className={`${rowClass} hist-row-clickable`}
                        onClick={() => setExpandedRoster(expandedRoster === r.roster_number ? null : r.roster_number)}
                      >
                        <td style={{ color: "var(--color-primary)", fontWeight: 600 }}>{r.roster_number}</td>
                        <td><PlanBadge plan={r.plan_type} /></td>
                        <td className="muted-text">{displayValue(r.bus_type)}</td>
                        <td>{displayValue(r.bus_number)}</td>
                        <td>{displayValue(r.driver_name)}</td>
                        <td className="muted-text">{displayValue(r.operator)}</td>
                        <td>{r.trip_count}</td>
                        <td className="routes-cell" title={routes.join(", ")}>
                          {routes.length > 2 ? `${routes.slice(0, 2).join(", ")} +${routes.length - 2}` : routes.join(", ") || "-"}
                        </td>
                        <td>{formatKm(r.total_km)}</td>
                        <td>{formatKm(r.dead_km)}</td>
                        <td>{displayValue(r.shift)}</td>
                        <td>{displayValue(r.night_halt)}</td>
                      </tr>
                      {expandedRoster === r.roster_number && r.trips?.length > 0 && (
                        <tr key={`${r.roster_number}-trips`}>
                          <td colSpan={12} style={{ padding: 0 }}>
                            <table className="nested-table">
                              <thead>
                                <tr>
                                  <th>Trip</th>
                                  <th>Code</th>
                                  <th>Route</th>
                                  <th>Start</th>
                                  <th>End</th>
                                  <th>KM</th>
                                  <th>Dead KM</th>
                                  <th>Total KM</th>
                                  <th>Travel</th>
                                  <th>Halt</th>
                                  <th>Start Pt</th>
                                  <th>End Pt</th>
                                </tr>
                              </thead>
                              <tbody>
                                {r.trips.map((t, i) => (
                                  <tr key={i}>
                                    <td>{t.trip_number}</td>
                                    <td className="muted-text">{displayValue(t.trip_code)}</td>
                                    <td style={{ fontWeight: 500 }}>{displayValue(t.route_name)}</td>
                                    <td>{displayValue(t.start_time)}</td>
                                    <td>{displayValue(t.end_time)}</td>
                                    <td>{t.km_running || "-"}</td>
                                    <td>{t.dead_km || "-"}</td>
                                    <td>{t.total_km || "-"}</td>
                                    <td>{t.travel_time_mins ? `${t.travel_time_mins}m` : "-"}</td>
                                    <td>{t.halt_mins ? `${t.halt_mins}m` : "-"}</td>
                                    <td className="muted-text">{displayValue(t.start_point)}</td>
                                    <td className="muted-text">{displayValue(t.end_point)}</td>
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          </td>
                        </tr>
                      )}
                    </>
                  );
                })}
                {sorted.length === 0 && (
                  <tr><td colSpan={12} style={{ textAlign: "center", color: "var(--color-text-light)" }}>No rosters match filters</td></tr>
                )}
              </tbody>
            </table>
          </div>
          <div className="table-footer">Showing {sorted.length} of {rosterRows.length} rosters</div>
        </>
      )}
    </>
  );
}

function TimelineView({ data, dates, onSelectDate }) {
  if (!data.length) return <div className="ms-empty"><p>No timeline data available.</p></div>;

  const maxKm = Math.max(...data.map((d) => d.total_km || 0));
  const maxRosters = Math.max(...data.map((d) => d.rosters || 0));

  return (
    <div className="hist-timeline">
      <div className="hist-timeline-header">
        <span>Daily ops overview — click a date to see details</span>
      </div>
      <div className="table-wrapper">
        <table className="data-table">
          <thead>
            <tr>
              <th>Date</th>
              <th>Day</th>
              <th>Rosters</th>
              <th>Ops</th>
              <th>Non-Ops</th>
              <th>Trips</th>
              <th>Buses</th>
              <th>Drivers</th>
              <th>Total KM</th>
              <th>Dead KM</th>
              <th>Dead %</th>
              <th>KM Bar</th>
            </tr>
          </thead>
          <tbody>
            {data.map((d) => {
              const isWeekend = ["Sat", "Sun"].includes(d.day_name);
              const deadPct = d.total_km > 0 ? (d.dead_km * 100 / d.total_km).toFixed(1) : 0;
              const barWidth = maxKm > 0 ? (d.total_km / maxKm * 100) : 0;

              return (
                <tr
                  key={d.plan_date}
                  className={`hist-row-clickable${isWeekend ? " hist-row-weekend" : ""}`}
                  onClick={() => onSelectDate(d.plan_date)}
                >
                  <td style={{ fontWeight: 600 }}>{d.plan_date}</td>
                  <td><DayBadge day={d.day_name} /></td>
                  <td>{d.rosters}</td>
                  <td style={{ color: "var(--color-success)" }}>{d.ops_rosters}</td>
                  <td className="muted-text">{d.non_ops_rosters}</td>
                  <td>{d.trips}</td>
                  <td>{d.buses}</td>
                  <td>{d.drivers}</td>
                  <td>{formatKm(d.total_km)}</td>
                  <td>{formatKm(d.dead_km)}</td>
                  <td>{deadPct}%</td>
                  <td style={{ minWidth: 120 }}>
                    <div className="hist-bar-bg">
                      <div className="hist-bar-fill" style={{ width: `${barWidth}%` }} />
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function PlanBadge({ plan }) {
  if (!plan) return <span className="muted-text">-</span>;
  const cls = plan === "Ops" ? "badge-success" : plan === "Non Ops" ? "badge-muted" : "badge-warning";
  return <span className={`plan-badge ${cls}`}>{plan}</span>;
}

function DayBadge({ day }) {
  const isWeekend = ["Sat", "Sun"].includes(day);
  const cls = day === "Sun" ? "badge-type-sunday" : day === "Sat" ? "badge-type-sat135" : "badge-type-weekday";
  return <span className={`type-badge ${cls}`}>{day}</span>;
}
