import { useState, useMemo } from "react";

function weightedAvg(items, valueKey) {
  let sumWV = 0, sumW = 0;
  items.forEach((r) => {
    const v = r[valueKey];
    const w = r.bookings || 0;
    if (v != null && w > 0) { sumWV += v * w; sumW += w; }
  });
  return sumW > 0 ? sumWV / sumW : null;
}

const SORT_OPTIONS = [
  { key: "totalBookings", label: "Bookings", desc: true },
  { key: "on_time_avg", label: "On Time %", desc: true },
  { key: "delayed_avg", label: "Delayed %", desc: true },
  { key: "ttDiff", label: "TT Diff", desc: true },
  { key: "ssk_pct", label: "SSK %", desc: true },
  { key: "cancelled", label: "Cancelled", desc: true },
  { key: "route_name", label: "Route Name", desc: false },
];

export default function RouteTable({ data, bookingMetrics, onRouteClick }) {
  const [sortKey, setSortKey] = useState("totalBookings");
  const [sortDesc, setSortDesc] = useState(true);

  const routes = useMemo(() => {
    if (!data || data.length === 0) return [];

    const byRoute = {};
    data.forEach((row) => {
      const key = row.route_id;
      if (!byRoute[key]) {
        byRoute[key] = { route_id: row.route_id, route_name: row.route_name, rows: [], totalBookings: 0 };
      }
      byRoute[key].rows.push(row);
      byRoute[key].totalBookings += row.bookings || 0;
    });

    return Object.values(byRoute).map((r) => {
      const onTime = weightedAvg(r.rows, "on_time_perc");
      const delayed = weightedAvg(r.rows, "delayed_perc");
      const beforeTime = weightedAvg(r.rows, "before_time_perc");
      const gpsMissing = weightedAvg(r.rows, "gps_missing_perc");
      const schedTT = weightedAvg(r.rows, "avg_scheduled_travel_time_min");
      const actualTT = weightedAvg(r.rows, "avg_travel_time_min");
      const ttDiff = schedTT != null && actualTT != null ? actualTT - schedTT : null;
      const m = bookingMetrics?.[r.route_id] || {};
      const totalValidated = r.rows.reduce((sum, row) => sum + (row.validated_bookings || 0), 0);
      const totalAttempted = r.rows.reduce((sum, row) => sum + (row.attempted_bookings || 0), 0);
      return {
        ...r,
        on_time_avg: onTime != null ? Number((onTime * 100).toFixed(1)) : null,
        delayed_avg: delayed != null ? Number((delayed * 100).toFixed(1)) : null,
        before_time_avg: beforeTime != null ? Number((beforeTime * 100).toFixed(1)) : null,
        gps_missing_avg: gpsMissing != null ? Number((gpsMissing * 100).toFixed(1)) : null,
        schedTT: schedTT != null ? Number(schedTT.toFixed(0)) : null,
        actualTT: actualTT != null ? Number(actualTT.toFixed(0)) : null,
        ttDiff: ttDiff != null ? Number(ttDiff.toFixed(0)) : null,
        ssk_pct: m.ssk_pct ?? null,
        cancelled: (m.system_cancelled || 0) + (m.user_cancelled || 0),
        rescheduled: (m.system_rescheduled || 0) + (m.user_rescheduled || 0),
        nps: m.nps ?? null,
        avg_rating: m.avg_rating ?? null,
        total_ratings: m.total_ratings ?? 0,
        totalValidated,
        totalAttempted,
      };
    });
  }, [data, bookingMetrics]);

  const sortedRoutes = useMemo(() => {
    return [...routes].sort((a, b) => {
      let av = a[sortKey], bv = b[sortKey];
      if (sortKey === "route_name") {
        av = (av || "").toLowerCase();
        bv = (bv || "").toLowerCase();
        return sortDesc ? bv.localeCompare(av) : av.localeCompare(bv);
      }
      av = av ?? -Infinity;
      bv = bv ?? -Infinity;
      return sortDesc ? bv - av : av - bv;
    });
  }, [routes, sortKey, sortDesc]);

  if (routes.length === 0) return null;

  const handleSort = (key) => {
    if (sortKey === key) {
      setSortDesc(!sortDesc);
    } else {
      setSortKey(key);
      const opt = SORT_OPTIONS.find((o) => o.key === key);
      setSortDesc(opt ? opt.desc : true);
    }
  };

  const sortIcon = (key) => {
    if (sortKey !== key) return "";
    return sortDesc ? " ▼" : " ▲";
  };

  return (
    <div className="table-container">
      <h3>Route-wise Breakdown <span className="table-hint">(click a route to drill down, click headers to sort)</span></h3>
      <div className="table-scroll">
      <table>
        <thead>
          <tr>
            <th className="sortable-th" onClick={() => handleSort("route_name")}>Route{sortIcon("route_name")}</th>
            <th className="sortable-th" onClick={() => handleSort("totalBookings")}>Bookings / Attempted / Validated{sortIcon("totalBookings")}</th>
            <th className="sortable-th" onClick={() => handleSort("on_time_avg")}>On Time %{sortIcon("on_time_avg")}</th>
            <th className="sortable-th" onClick={() => handleSort("delayed_avg")}>Delayed %{sortIcon("delayed_avg")}</th>
            <th className="sortable-th" onClick={() => handleSort("before_time_avg")}>Before Time %{sortIcon("before_time_avg")}</th>
            <th className="sortable-th" onClick={() => handleSort("gps_missing_avg")}>GPS Missing %{sortIcon("gps_missing_avg")}</th>
            <th className="sortable-th" onClick={() => handleSort("schedTT")}>Sched. TT{sortIcon("schedTT")}</th>
            <th className="sortable-th" onClick={() => handleSort("actualTT")}>Actual TT{sortIcon("actualTT")}</th>
            <th className="sortable-th" onClick={() => handleSort("ttDiff")}>Diff{sortIcon("ttDiff")}</th>
            <th className="sortable-th" onClick={() => handleSort("ssk_pct")}>SSK %{sortIcon("ssk_pct")}</th>
            <th className="sortable-th" onClick={() => handleSort("cancelled")}>Cancelled{sortIcon("cancelled")}</th>
            <th className="sortable-th" onClick={() => handleSort("rescheduled")}>Rescheduled{sortIcon("rescheduled")}</th>
            <th className="sortable-th" onClick={() => handleSort("nps")}>CSAT{sortIcon("nps")}</th>
            <th className="sortable-th" onClick={() => handleSort("avg_rating")}>Rating{sortIcon("avg_rating")}</th>
          </tr>
        </thead>
        <tbody>
          {sortedRoutes.map((r) => (
            <tr
              key={r.route_id}
              className="route-row-clickable"
              onClick={() => onRouteClick(r.route_id, r.route_name)}
            >
              <td className="route-name-link" title={r.route_id}>{r.route_name}</td>
              <td>{r.totalBookings.toLocaleString()} / {r.totalAttempted || 0} / {r.totalValidated || 0}</td>
              <td className={r.on_time_avg >= 90 ? "cell-good" : "cell-bad"}>
                {r.on_time_avg != null ? `${r.on_time_avg}%` : "—"}
              </td>
              <td className={r.delayed_avg <= 10 ? "cell-good" : "cell-bad"}>
                {r.delayed_avg != null ? <>{r.delayed_avg}% <span className="pax-count">({Math.round(r.delayed_avg * r.totalBookings / 100)})</span></> : "—"}
              </td>
              <td className={r.before_time_avg > 5 ? "cell-bad" : ""}>
                {r.before_time_avg != null ? <>{r.before_time_avg}% <span className="pax-count">({Math.round(r.before_time_avg * r.totalBookings / 100)})</span></> : "—"}
              </td>
              <td>{r.gps_missing_avg != null ? `${r.gps_missing_avg}%` : "—"}</td>
              <td>{r.schedTT ? `${r.schedTT} min` : "—"}</td>
              <td>{r.actualTT ? `${r.actualTT} min` : "—"}</td>
              <td className={
                r.ttDiff > 5 ? "cell-bad" :
                r.ttDiff < -5 ? "cell-good" :
                ""
              }>
                {r.ttDiff !== null ? `${r.ttDiff > 0 ? "+" : ""}${r.ttDiff} min` : "—"}
              </td>
              <td>{r.ssk_pct != null ? `${r.ssk_pct}%` : "—"}</td>
              <td className={r.cancelled > 0 ? "cell-bad" : ""}>{r.cancelled}</td>
              <td className={r.rescheduled > 0 ? "cell-warn" : ""}>{r.rescheduled}</td>
              <td className={r.nps != null ? (r.nps >= 50 ? "cell-good" : r.nps < 0 ? "cell-bad" : "cell-warn") : ""}>
                {r.nps != null ? r.nps : "—"}
              </td>
              <td>{r.avg_rating != null ? `${r.avg_rating} (${r.total_ratings})` : "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
      </div>
    </div>
  );
}
