import { useState, useEffect, useMemo } from "react";
import { fetchMonthStartForecast, fetchDailyUpdateForecast } from "../api/client";

const fmt = (n, decimals = 0) => {
  if (n == null || isNaN(n)) return "-";
  return Number(n).toLocaleString("en-IN", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
};

const pct = (n) => {
  if (n == null || isNaN(n)) return "-";
  const v = n > 1 ? n : n * 100;
  return v.toFixed(1) + "%";
};

function SummaryCard({ label, plan, actual, projected, unit = "", format = "number" }) {
  const fmtVal = (v) => {
    if (v == null) return "-";
    if (format === "currency") return "₹" + fmt(v, 0);
    if (format === "pct") return pct(v);
    return fmt(v, format === "decimal" ? 1 : 0);
  };

  const variance = projected && plan ? ((projected - plan) / plan) * 100 : null;

  return (
    <div className="forecast-card">
      <div className="forecast-card-label">{label}</div>
      <div className="forecast-card-plan">
        <span className="fc-label">Plan</span>
        <span className="fc-value">{fmtVal(plan)}</span>
      </div>
      {actual != null && (
        <div className="forecast-card-actual">
          <span className="fc-label">Actual</span>
          <span className="fc-value fc-actual">{fmtVal(actual)}</span>
        </div>
      )}
      {projected != null && (
        <div className="forecast-card-projected">
          <span className="fc-label">Projected</span>
          <span className="fc-value fc-projected">{fmtVal(projected)}</span>
          {variance != null && (
            <span className={`fc-variance ${variance >= 0 ? "positive" : "negative"}`}>
              {variance >= 0 ? "+" : ""}{variance.toFixed(1)}%
            </span>
          )}
        </div>
      )}
    </div>
  );
}

function DailyTable({ daily, mode }) {
  const isUpdating = mode === "daily-update";

  return (
    <div className="forecast-table-wrap">
      <table className="forecast-table">
        <thead>
          <tr>
            <th>Date</th>
            <th>Day</th>
            {isUpdating && <th>Source</th>}
            <th className="num">Buses</th>
            <th className="num">Trips</th>
            <th className="num">Revenue (GTV)</th>
            <th className="num">SSK %</th>
            <th className="num">Fare/KM</th>
            <th className="num">ASK</th>
            <th className="num">KM</th>
          </tr>
        </thead>
        <tbody>
          {daily.map((d) => {
            const isActual = d.source === "actual";
            const rowClass = isActual ? "row-actual" : d.source === "forecast" ? "row-forecast" : "";

            // Pick the right values to display
            const buses = isActual ? d.actual_buses : (d.adjusted_buses || d.plan_buses);
            const trips = isActual ? d.actual_trips : d.plan_trips;
            const gtv = isActual ? d.actual_gtv : (d.adjusted_gtv || d.plan_gtv);
            const sskPct = isActual ? d.actual_ssk_pct : (d.adjusted_ssk_pct || d.plan_ssk_pct * 100);
            const fareKm = isActual ? d.actual_fare_per_km : (d.adjusted_fare_per_km || d.plan_fare_per_km);

            return (
              <tr key={d.date} className={rowClass}>
                <td>{d.date.slice(5)}</td>
                <td>{d.day_of_week?.slice(0, 3)}</td>
                {isUpdating && (
                  <td>
                    <span className={`source-badge ${d.source}`}>
                      {d.source === "actual" ? "Actual" : "Forecast"}
                    </span>
                  </td>
                )}
                <td className="num">{fmt(buses)}</td>
                <td className="num">{fmt(trips)}</td>
                <td className="num">₹{fmt(gtv)}</td>
                <td className="num">{pct(sskPct / 100)}</td>
                <td className="num">₹{fmt(fareKm, 2)}</td>
                <td className="num">{fmt(d.plan_ask)}</td>
                <td className="num">{fmt(d.plan_km)}</td>
              </tr>
            );
          })}
        </tbody>
        <tfoot>
          <tr>
            <td colSpan={isUpdating ? 3 : 2}><strong>Total / Avg</strong></td>
            <td className="num">
              <strong>{fmt(daily.reduce((s, d) => s + (d.plan_buses || 0), 0) / daily.length, 1)}</strong>
            </td>
            <td className="num">
              <strong>{fmt(daily.reduce((s, d) => s + (d.plan_trips || 0), 0))}</strong>
            </td>
            <td className="num">
              <strong>₹{fmt(daily.reduce((s, d) => s + (d.plan_gtv || 0), 0))}</strong>
            </td>
            <td className="num">-</td>
            <td className="num">-</td>
            <td className="num">
              <strong>{fmt(daily.reduce((s, d) => s + (d.plan_ask || 0), 0))}</strong>
            </td>
            <td className="num">
              <strong>{fmt(daily.reduce((s, d) => s + (d.plan_km || 0), 0))}</strong>
            </td>
          </tr>
        </tfoot>
      </table>
    </div>
  );
}

function MiniBar({ daily, metricKey, label, color = "#4f46e5" }) {
  const vals = daily.map((d) => d[metricKey] || 0);
  const max = Math.max(...vals, 1);

  return (
    <div className="mini-chart">
      <div className="mini-chart-label">{label}</div>
      <div className="mini-chart-bars">
        {vals.map((v, i) => (
          <div
            key={i}
            className="mini-bar"
            style={{
              height: `${(v / max) * 100}%`,
              backgroundColor: daily[i].source === "actual" ? "#10b981" : color,
            }}
            title={`${daily[i].date}: ${fmt(v)}`}
          />
        ))}
      </div>
      <div className="mini-chart-dates">
        <span>Apr 1</span>
        <span>Apr 30</span>
      </div>
    </div>
  );
}

export default function ForecastView() {
  const [mode, setMode] = useState("month-start");
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const result = mode === "month-start"
        ? await fetchMonthStartForecast("2026-04")
        : await fetchDailyUpdateForecast("2026-04");
      setData(result);
    } catch (err) {
      setError(err.response?.data?.detail || err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, [mode]);

  const summary = data?.summary;
  const daily = data?.daily || [];

  return (
    <div className="forecast-view">
      <div className="forecast-header">
        <h2>April 2026 Forecast</h2>
        <div className="forecast-mode-toggle">
          <button
            className={mode === "month-start" ? "active" : ""}
            onClick={() => setMode("month-start")}
          >
            Month Start
          </button>
          <button
            className={mode === "daily-update" ? "active" : ""}
            onClick={() => setMode("daily-update")}
          >
            Daily Update
          </button>
        </div>
      </div>

      {loading && <div className="loading">Loading forecast...</div>}
      {error && <div className="error">Error: {error}</div>}

      {summary && !loading && (
        <>
          {/* Summary Cards */}
          <div className="forecast-cards">
            <SummaryCard
              label="Total Revenue"
              plan={summary.plan_total_revenue || summary.total_revenue}
              actual={summary.actual_revenue_so_far}
              projected={summary.projected_total_revenue}
              format="currency"
            />
            <SummaryCard
              label="Avg SSK %"
              plan={summary.plan_avg_ssk_pct || summary.avg_ssk_pct}
              format="pct"
            />
            <SummaryCard
              label="Avg Fare / KM"
              plan={summary.plan_avg_fare_per_km || summary.avg_fare_per_km}
              format="decimal"
              unit="₹"
            />
            <SummaryCard
              label="Avg Buses / Day"
              plan={summary.plan_avg_buses || summary.avg_buses}
              format="decimal"
            />
          </div>

          {mode === "daily-update" && summary.actual_days > 0 && (
            <div className="forecast-adjustment-banner">
              <strong>{summary.actual_days} days</strong> of actuals loaded.
              Revenue adjustment factor: <strong>{summary.gtv_adjustment_factor}x</strong>
              {summary.revenue_variance_pct !== 0 && (
                <span className={summary.revenue_variance_pct >= 0 ? "positive" : "negative"}>
                  {" "}({summary.revenue_variance_pct >= 0 ? "+" : ""}{summary.revenue_variance_pct}% vs plan)
                </span>
              )}
            </div>
          )}

          {mode === "daily-update" && summary.actual_days === 0 && (
            <div className="forecast-adjustment-banner muted">
              No actuals available yet. Showing plan forecast.
            </div>
          )}

          {/* Mini Charts */}
          <div className="forecast-charts">
            <MiniBar daily={daily} metricKey="plan_gtv" label="Daily Revenue" color="#4f46e5" />
            <MiniBar daily={daily} metricKey="plan_buses" label="Buses" color="#0891b2" />
            <MiniBar daily={daily} metricKey="plan_trips" label="Trips" color="#7c3aed" />
          </div>

          {/* Daily Table */}
          <DailyTable daily={daily} mode={mode} />
        </>
      )}
    </div>
  );
}
