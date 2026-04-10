import { useState, useEffect } from "react";
import { fetchForecastScorecard } from "../api/client";
import { CATEGORY_LABELS, ALL_CATEGORIES, METRICS } from "../constants/forecast";

const METRIC_TOOLTIPS = {
  "SSK %": "Seat-KM Sold as a percentage of Available Seat-KM",
  "Fare/KM": "Revenue per kilometer (excluding GST)",
  "ASK": "Available Seat Kilometers — total capacity offered",
  "SSK": "Sold Seat Kilometers — actual seats sold times distance",
  "GTV": "Gross Transaction Value — total revenue including GST",
};

const fmt = (n, decimals = 0) => {
  if (n == null || isNaN(n)) return "-";
  return Number(n).toLocaleString("en-IN", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
};

const fmtVal = (v, format) => {
  if (v == null || isNaN(v)) return "-";
  if (format === "pct") return v.toFixed(1) + "%";
  if (format === "currency") return "\u20B9" + fmt(v, 2);
  if (format === "decimal") return fmt(v, 1);
  return fmt(v, 0);
};

function MetricRow({ label, plan, forecast, actual, format, indent = false }) {
  const planStr = fmtVal(plan, format);
  const forecastStr = fmtVal(forecast, format);
  const actualStr = fmtVal(actual, format);

  const actualVsPlan = actual != null && plan != null && plan > 0
    ? ((actual - plan) / plan) * 100
    : null;

  return (
    <tr className={indent ? "sc-row-indent" : "sc-row-main"}>
      <td className="sc-metric-label">{label}</td>
      <td className="sc-val">{planStr}</td>
      <td className="sc-val">{forecastStr}</td>
      <td className="sc-val">
        {actualStr}
        {actualVsPlan != null && (
          <span className={`sc-delta ${actualVsPlan >= 0 ? "positive" : "negative"}`}>
            {actualVsPlan >= 0 ? "+" : ""}{actualVsPlan.toFixed(1)}%
          </span>
        )}
      </td>
    </tr>
  );
}

function ScorecardTable({ planData, forecastData }) {
  if (!planData) return null;

  const plan = planData.scorecard || {};
  const forecast = forecastData?.scorecard || null;

  // Build actual-only scorecard from actual days in forecastData
  let actual = null;
  if (forecastData?.daily) {
    const actualDays = forecastData.daily.filter((d) => d.source === "actual");
    if (actualDays.length > 0) {
      const totals = { ask_total: 0, total_ssk: 0, total_revenue: 0, total_ridership: 0, trips: 0 };
      actualDays.forEach((d) => {
        totals.ask_total += d.ask_total || 0;
        totals.total_ssk += d.total_ssk || 0;
        totals.total_revenue += d.total_revenue || 0;
        totals.total_ridership += d.total_ridership || 0;
        totals.trips += d.trips || 0;
      });
      const days = actualDays.length;
      const rev_ex = totals.total_revenue / 1.05;
      actual = {
        overall: {
          ssk_pct: totals.ask_total > 0 ? (totals.total_ssk / totals.ask_total * 100) : 0,
          fare_per_km_ex_gst: totals.total_ssk > 0 ? (rev_ex / totals.total_ssk) : 0,
          total_revenue: totals.total_revenue,
          revenue_ex_gst: rev_ex,
          total_ridership: totals.total_ridership,
          total_trips: totals.trips,
          days,
        },
      };
    }
  }

  return (
    <div className="scorecard-table-wrap">
      <table className="scorecard-table">
        <thead>
          <tr>
            <th className="sc-metric-label">Metric</th>
            <th className="sc-val">Month Start</th>
            <th className="sc-val">Current Forecast</th>
            <th className="sc-val">Actual (to date)</th>
          </tr>
        </thead>
        <tbody>
          <tr className="sc-section-header">
            <td colSpan={4}>Overall</td>
          </tr>
          {METRICS.map((m) => (
            <MetricRow
              key={`overall-${m.key}`}
              label={m.label}
              plan={plan.overall?.[m.key]}
              forecast={forecast?.overall?.[m.key]}
              actual={actual?.overall?.[m.key]}
              format={m.format}
            />
          ))}
          <MetricRow
            label="Total Revenue"
            plan={plan.overall?.total_revenue}
            forecast={forecast?.overall?.total_revenue}
            actual={actual?.overall?.total_revenue}
            format="number"
          />
          <MetricRow
            label="Revenue Ex GST"
            plan={plan.overall?.revenue_ex_gst}
            forecast={forecast?.overall?.revenue_ex_gst}
            actual={actual?.overall?.revenue_ex_gst}
            format="number"
          />

          {ALL_CATEGORIES.map((cat, idx) => (
            <CategorySection
              key={cat}
              index={idx + 1}
              label={CATEGORY_LABELS[cat]}
              plan={plan[cat]}
              forecast={forecast?.[cat]}
              actual={actual?.[cat]}
            />
          ))}
        </tbody>
      </table>
    </div>
  );
}

function CategorySection({ index, label, plan, forecast, actual }) {
  return (
    <>
      <tr className="sc-section-header">
        <td colSpan={4}>{index}) {label}</td>
      </tr>
      {METRICS.map((m) => (
        <MetricRow
          key={`${label}-${m.key}`}
          label={m.label}
          plan={plan?.[m.key]}
          forecast={forecast?.[m.key]}
          actual={actual?.[m.key]}
          format={m.format}
          indent
        />
      ))}
    </>
  );
}

function WeeklyBreakdown({ weekly }) {
  if (!weekly || weekly.length === 0) return null;

  return (
    <div className="scorecard-weekly">
      <h3>Weekly Breakdown</h3>
      <div className="weekly-cards">
        {weekly.map((wk) => (
          <div key={wk.week} className="weekly-card">
            <div className="weekly-card-header">Week {wk.week}</div>
            <div className="weekly-card-body">
              <div className="weekly-stat">
                <span className="weekly-label">SSK %</span>
                <span className="weekly-value">{fmtVal(wk.overall?.ssk_pct, "pct")}</span>
              </div>
              <div className="weekly-stat">
                <span className="weekly-label">Fare/KM</span>
                <span className="weekly-value">{fmtVal(wk.overall?.fare_per_km_ex_gst, "currency")}</span>
              </div>
              <div className="weekly-stat">
                <span className="weekly-label">Revenue</span>
                <span className="weekly-value">{"\u20B9"}{fmt(wk.overall?.total_revenue)}</span>
              </div>
              <div className="weekly-stat">
                <span className="weekly-label">Trips</span>
                <span className="weekly-value">{fmt(wk.overall?.total_trips)}</span>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function RosterModal({ day, onClose }) {
  const [expandedRoster, setExpandedRoster] = useState(null);
  if (!day) return null;

  // Close on Escape key
  useEffect(() => {
    const handleKeyDown = (e) => { if (e.key === "Escape") onClose(); };
    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [onClose]);

  const rosters = day.rosters || [];
  const isActual = day.source === "actual";
  const sskPct = day.ssk_pct != null ? (day.ssk_pct > 1 ? day.ssk_pct : day.ssk_pct * 100) : 0;

  return (
    <div className="modal-overlay" onClick={onClose} role="dialog" aria-modal="true" aria-label={`${day.date} roster details`}>
      <div className="modal-content modal-wide" style={{ maxWidth: isActual ? 1100 : 900 }} onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h3>
            {day.date} ({day.day_of_week})
            {isActual
              ? " - Plan vs Actual"
              : " - Roster Predictions"}
          </h3>
          <button className="modal-close" onClick={onClose} aria-label="Close dialog">&times;</button>
        </div>
        <div className="sc-modal-summary">
          <span>Trips: <strong>{fmt(day.trips)}</strong></span>
          <span>SSK%: <strong>{sskPct.toFixed(1)}%</strong></span>
          <span>Revenue: <strong>{"\u20B9"}{fmt(day.total_revenue)}</strong></span>
          <span>Rosters: <strong>{rosters.length}</strong></span>
          {isActual && <span className="source-badge actual">Actual</span>}
        </div>
        <div className="modal-body" style={{ maxHeight: 500, overflowY: "auto", padding: "0 20px 20px" }}>
          {rosters.length === 0 ? (
            <p style={{ color: "var(--color-text-muted)", padding: 16 }}>No roster data for this day.</p>
          ) : isActual ? (
            <ActualRosterTable rosters={rosters} expandedRoster={expandedRoster} setExpandedRoster={setExpandedRoster} />
          ) : (
            <ForecastRosterTable rosters={rosters} expandedRoster={expandedRoster} setExpandedRoster={setExpandedRoster} />
          )}
        </div>
      </div>
    </div>
  );
}

function ForecastRosterTable({ rosters, expandedRoster, setExpandedRoster }) {
  return (
    <table className="scorecard-daily-table">
      <thead>
        <tr>
          <th>Roster</th>
          <th>Bus</th>
          <th className="num">Trips</th>
          <th className="num">KM</th>
          <th className="num">ASK</th>
          <th className="num">SSK</th>
          <th className="num">SSK%</th>
          <th className="num">Revenue</th>
          <th className="num">Riders</th>
        </tr>
      </thead>
      <tbody>
        {rosters.map((r) => {
          const rSskPct = r.ssk_pct != null ? (r.ssk_pct > 1 ? r.ssk_pct : r.ssk_pct * 100) : 0;
          const isExpanded = expandedRoster === r.roster_id;
          return (
            <>
              <tr key={r.roster_id} className="sc-roster-row" onClick={() => setExpandedRoster(isExpanded ? null : r.roster_id)}>
                <td className="sc-roster-name">
                  <span className="sc-expand-icon">{isExpanded ? "\u25BC" : "\u25B6"}</span>
                  {r.roster_number || `#${r.roster_id}`}
                </td>
                <td>{r.bus_id || "-"}</td>
                <td className="num">{r.trip_count}</td>
                <td className="num">{fmt(r.planned_km)}</td>
                <td className="num">{fmt(r.ask_total)}</td>
                <td className="num">{fmt(r.total_ssk)}</td>
                <td className="num">{rSskPct.toFixed(1)}%</td>
                <td className="num">{"\u20B9"}{fmt(r.total_revenue)}</td>
                <td className="num">{fmt(r.total_ridership)}</td>
              </tr>
              {isExpanded && r.trips?.map((t, idx) => (
                <tr key={`${r.roster_id}-${idx}`} className="sc-trip-row">
                  <td colSpan={2} style={{ paddingLeft: 32 }}>
                    T{t.trip_number} - {t.route_name || t.route_id || "?"}
                    {t.start_time && <span className="sc-trip-time">{t.start_time}</span>}
                  </td>
                  <td className="num">1</td>
                  <td className="num">{fmt(t.km)}</td>
                  <td className="num">{fmt(t.ask)}</td>
                  <td className="num">{fmt(t.ssk)}</td>
                  <td className="num">{t.ask > 0 ? ((t.ssk / t.ask) * 100).toFixed(1) : "0.0"}%</td>
                  <td className="num">{"\u20B9"}{fmt(t.revenue)}</td>
                  <td className="num">{fmt(t.ridership)}</td>
                </tr>
              ))}
            </>
          );
        })}
      </tbody>
    </table>
  );
}

function ActualRosterTable({ rosters, expandedRoster, setExpandedRoster }) {
  return (
    <table className="scorecard-daily-table">
      <thead>
        <tr>
          <th>Roster</th>
          <th>Bus</th>
          <th className="num">Trips</th>
          <th className="num sc-col-plan">Plan Rev</th>
          <th className="num sc-col-actual">Actual Rev</th>
          <th className="num sc-col-plan">Plan SSK</th>
          <th className="num sc-col-actual">Actual SSK</th>
          <th className="num sc-col-plan">Plan Riders</th>
          <th className="num sc-col-actual">Actual Riders</th>
        </tr>
      </thead>
      <tbody>
        {rosters.map((r) => {
          const isExpanded = expandedRoster === r.roster_id;
          const hasActual = r.actual_revenue > 0;
          const revDelta = hasActual && r.plan_revenue > 0
            ? ((r.actual_revenue - r.plan_revenue) / r.plan_revenue * 100)
            : null;
          return (
            <>
              <tr key={r.roster_id} className="sc-roster-row" onClick={() => setExpandedRoster(isExpanded ? null : r.roster_id)}>
                <td className="sc-roster-name">
                  <span className="sc-expand-icon">{isExpanded ? "\u25BC" : "\u25B6"}</span>
                  {r.roster_number || `#${r.roster_id}`}
                </td>
                <td>{r.bus_id || "-"}</td>
                <td className="num">{r.trip_count}</td>
                <td className="num sc-col-plan">{"\u20B9"}{fmt(r.plan_revenue)}</td>
                <td className="num sc-col-actual">
                  {hasActual ? <>{"\u20B9"}{fmt(r.actual_revenue)}</> : "-"}
                  {revDelta != null && (
                    <span className={`sc-delta ${revDelta >= 0 ? "positive" : "negative"}`}>
                      {revDelta >= 0 ? "+" : ""}{revDelta.toFixed(0)}%
                    </span>
                  )}
                </td>
                <td className="num sc-col-plan">{fmt(r.plan_ssk)}</td>
                <td className="num sc-col-actual">{hasActual ? fmt(r.actual_ssk) : "-"}</td>
                <td className="num sc-col-plan">{fmt(r.plan_ridership)}</td>
                <td className="num sc-col-actual">{hasActual ? fmt(r.actual_ridership) : "-"}</td>
              </tr>
              {isExpanded && r.trips?.map((t, idx) => {
                const tHasActual = t.actual_revenue != null && t.actual_revenue > 0;
                return (
                  <tr key={`${r.roster_id}-${idx}`} className="sc-trip-row">
                    <td colSpan={2} style={{ paddingLeft: 32 }}>
                      T{t.trip_number} - {t.route_name || t.route_id || "?"}
                      {t.start_time && <span className="sc-trip-time">{t.start_time}</span>}
                    </td>
                    <td className="num">1</td>
                    <td className="num sc-col-plan">{"\u20B9"}{fmt(t.plan_revenue)}</td>
                    <td className="num sc-col-actual">{tHasActual ? <>{"\u20B9"}{fmt(t.actual_revenue)}</> : "-"}</td>
                    <td className="num sc-col-plan">{fmt(t.plan_ssk)}</td>
                    <td className="num sc-col-actual">{tHasActual ? fmt(t.actual_ssk) : "-"}</td>
                    <td className="num sc-col-plan">{fmt(t.plan_ridership)}</td>
                    <td className="num sc-col-actual">{tHasActual ? fmt(t.actual_ridership) : "-"}</td>
                  </tr>
                );
              })}
            </>
          );
        })}
      </tbody>
    </table>
  );
}

function DailyDetail({ daily }) {
  const [expanded, setExpanded] = useState(false);
  const [selectedDay, setSelectedDay] = useState(null);
  if (!daily || daily.length === 0) return null;

  return (
    <div className="scorecard-daily">
      <button className="sc-toggle" onClick={() => setExpanded(!expanded)}>
        {expanded ? "Hide" : "Show"} Daily Detail ({daily.length} days)
      </button>
      {expanded && (
        <div className="scorecard-daily-table-wrap">
          <table className="scorecard-daily-table">
            <thead>
              <tr>
                <th>Date</th>
                <th>Day</th>
                <th>Source</th>
                <th className="num">Trips</th>
                <th className="num">ASK</th>
                <th className="num">SSK</th>
                <th className="num">SSK %</th>
                <th className="num">Revenue</th>
                <th className="num">Fare/KM</th>
              </tr>
            </thead>
            <tbody>
              {daily.map((d) => {
                const sskPct = d.ssk_pct != null ? (d.ssk_pct > 1 ? d.ssk_pct : d.ssk_pct * 100) : 0;
                const hasRosters = d.rosters && d.rosters.length > 0;
                return (
                  <tr
                    key={d.date}
                    className={`${d.source === "actual" ? "row-actual" : "row-forecast"} ${hasRosters ? "sc-clickable" : ""}`}
                    onClick={() => hasRosters && setSelectedDay(d)}
                  >
                    <td>{d.date.slice(5)}</td>
                    <td>{d.day_of_week?.slice(0, 3)}</td>
                    <td>
                      <span className={`source-badge ${d.source}`}>
                        {d.source === "actual" ? "Actual" : "Forecast"}
                      </span>
                    </td>
                    <td className="num">{fmt(d.trips)}</td>
                    <td className="num">{fmt(d.ask_total)}</td>
                    <td className="num">{fmt(d.total_ssk)}</td>
                    <td className="num">{sskPct.toFixed(1)}%</td>
                    <td className="num">{"\u20B9"}{fmt(d.total_revenue)}</td>
                    <td className="num">{"\u20B9"}{fmtVal(d.fare_per_km_ex_gst, "decimal")}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      {selectedDay && <RosterModal day={selectedDay} onClose={() => setSelectedDay(null)} />}
    </div>
  );
}

export default function ScorecardView() {
  const [mode, setMode] = useState("plan");
  const [lookbackWeeks, setLookbackWeeks] = useState(4);
  const [month] = useState("2026-04");
  const [planData, setPlanData] = useState(null);
  const [liveData, setLiveData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const planResult = await fetchForecastScorecard(month, "plan", lookbackWeeks);
      setPlanData(planResult);
      if (mode === "live") {
        const liveResult = await fetchForecastScorecard(month, "live", lookbackWeeks);
        setLiveData(liveResult);
      } else {
        setLiveData(null);
      }
    } catch (err) {
      setError(err.response?.data?.detail || err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, [mode, lookbackWeeks]);

  const activeData = mode === "live" ? liveData : planData;
  const metadata = activeData?.metadata;

  return (
    <div className="scorecard-view">
      <div className="scorecard-header">
        <h2>April 2026 Scorecard</h2>
        <div className="scorecard-controls">
          <div className="sc-mode-toggle">
            <button className={mode === "plan" ? "active" : ""} onClick={() => setMode("plan")}>
              Plan
            </button>
            <button className={mode === "live" ? "active" : ""} onClick={() => setMode("live")}>
              Live
            </button>
          </div>
          <div className="sc-lookback">
            <label>Lookback:</label>
            <select value={lookbackWeeks} onChange={(e) => setLookbackWeeks(Number(e.target.value))}>
              <option value={2}>2 weeks</option>
              <option value={4}>4 weeks</option>
              <option value={6}>6 weeks</option>
              <option value={8}>8 weeks</option>
            </select>
          </div>
        </div>
      </div>

      {loading && <div className="loading">Loading scorecard...</div>}
      {error && <div className="error">Error: {error}</div>}

      {metadata && !loading && (
        <div className="scorecard-meta">
          <span>Mode: <strong>{metadata.mode}</strong></span>
          <span>Lookback: <strong>{metadata.lookback_weeks}w</strong></span>
          {metadata.actual_days > 0 && (
            <span>Actual days: <strong>{metadata.actual_days}</strong></span>
          )}
          {metadata.buffer_rosters > 0 && (
            <span>Buffer: <strong>{metadata.buffer_rosters} roster(s)</strong></span>
          )}
          {metadata.unmapped_routes?.length > 0 && (
            <span className="sc-warning">
              {metadata.unmapped_routes.length} unmapped route(s)
            </span>
          )}
        </div>
      )}

      {activeData && !loading && (
        <>
          <ScorecardTable
            planData={planData}
            forecastData={mode === "live" ? liveData : null}
          />
          <WeeklyBreakdown weekly={activeData.weekly} />
          <DailyDetail daily={activeData.daily} />
        </>
      )}
    </div>
  );
}
