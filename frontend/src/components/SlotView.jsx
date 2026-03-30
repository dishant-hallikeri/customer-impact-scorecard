import { useState, useEffect, useMemo } from "react";
import { fetchSlotAdherence, fetchStopDetail } from "../api/client";
import StopView from "./StopView";
import SurveySection from "./SurveySection";

function cellColor(val) {
  if (val === null || val === undefined) return "#f1f5f9";
  if (val >= 90) return "#dcfce7";
  if (val >= 70) return "#fef9c3";
  if (val >= 50) return "#fed7aa";
  return "#fecaca";
}

function weightedAvg(items, valueKey, weightKey) {
  let sumWV = 0, sumW = 0;
  items.forEach((r) => {
    const v = r[valueKey];
    const w = r[weightKey] || 0;
    if (v != null && w > 0) { sumWV += v * w; sumW += w; }
  });
  return sumW > 0 ? sumWV / sumW : null;
}

export default function SlotView({ routeId, routeName, startDate, endDate, onBack }) {
  const [data, setData] = useState([]);
  const [slots, setSlots] = useState([]);
  const [dates, setDates] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [expandedSlot, setExpandedSlot] = useState(null);
  const [selectedTrip, setSelectedTrip] = useState(null);
  const [stopData, setStopData] = useState(null);
  const [stopLoading, setStopLoading] = useState(false);

  useEffect(() => {
    setLoading(true);
    fetchSlotAdherence(routeId, startDate, endDate)
      .then((res) => {
        setData(res.data);
        setSlots(res.slots);
        setDates(res.dates);
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [routeId, startDate, endDate]);

  // Group by slot for the summary view
  const slotSummary = useMemo(() => {
    const bySlot = {};
    data.forEach((row) => {
      if (!bySlot[row.slot]) {
        bySlot[row.slot] = {
          slot: row.slot,
          rows: [],
          totalBookings: 0,
          totalOnTimeStops: 0,
          totalStopsExclGps: 0,
          totalDelayedStops: 0,
          totalBeforeTimeStops: 0,
          totalGpsMissingStops: 0,
          totalStops: 0,
          tripIds: new Set(),
          totalSystemCancelled: 0,
          totalSystemRescheduled: 0,
          totalUserCancelled: 0,
          totalUserRescheduled: 0,
          totalSsk: 0,
          totalAsk: 0,
          totalValidated: 0,
          totalAttempted: 0,
        };
      }
      const s = bySlot[row.slot];
      s.rows.push(row);
      s.totalBookings += row.bookings || 0;
      s.totalOnTimeStops += row.on_time_stops || 0;
      s.totalStopsExclGps += row.total_stops_excl_gps || 0;
      s.totalDelayedStops += row.delayed_stops || 0;
      s.totalBeforeTimeStops += row.before_time_stops || 0;
      s.totalGpsMissingStops += row.gps_missing_stops || 0;
      s.totalStops += row.total_stops || 0;
      s.tripIds.add(row.trip_id);
      s.totalSystemCancelled += row.system_cancelled || 0;
      s.totalSystemRescheduled += row.system_rescheduled || 0;
      s.totalUserCancelled += row.user_cancelled || 0;
      s.totalUserRescheduled += row.user_rescheduled || 0;
      s.totalSsk += row.ssk || 0;
      s.totalAsk += row.ask || 0;
      s.totalValidated += row.validated_bookings || 0;
      s.totalAttempted += row.attempted_bookings || 0;
    });

    return Object.values(bySlot).map((s) => {
      const onTimePct = s.totalStopsExclGps > 0
        ? (s.totalOnTimeStops / s.totalStopsExclGps * 100).toFixed(1) : null;
      const delayedPct = s.totalStops > 0
        ? (s.totalDelayedStops / s.totalStops * 100).toFixed(1) : null;
      const beforeTimePct = s.totalStops > 0
        ? (s.totalBeforeTimeStops / s.totalStops * 100).toFixed(1) : null;
      const avgDelay = weightedAvg(s.rows, "avg_delay_min", "bookings");
      const schedTT = weightedAvg(s.rows, "scheduled_tt_min", "bookings");
      const actualTT = weightedAvg(s.rows, "actual_tt_min", "bookings");
      const excessTT = schedTT != null && actualTT != null ? actualTT - schedTT : null;

      const cancelled = s.totalSystemCancelled + s.totalUserCancelled;
      const rescheduled = s.totalSystemRescheduled + s.totalUserRescheduled;
      const sskPct = s.totalAsk > 0 ? (s.totalSsk / s.totalAsk * 100).toFixed(1) : null;

      return {
        ...s,
        numTrips: s.tripIds.size,
        onTimePct,
        delayedPct,
        beforeTimePct,
        avgDelay: avgDelay != null ? avgDelay.toFixed(1) : null,
        schedTT: schedTT != null ? schedTT.toFixed(0) : null,
        actualTT: actualTT != null ? actualTT.toFixed(0) : null,
        excessTT: excessTT != null ? excessTT.toFixed(1) : null,
        cancelled,
        rescheduled,
        sskPct,
      };
    }).sort((a, b) => a.slot.localeCompare(b.slot));
  }, [data]);

  // Date-level lookup for expanded slot
  const dateLookup = useMemo(() => {
    const map = {};
    data.forEach((row) => {
      const key = `${row.slot}|${row.date}`;
      map[key] = row;
    });
    return map;
  }, [data]);

  const handleCellClick = async (row) => {
    if (!row || !row.trip_id) return;
    setSelectedTrip({ tripId: row.trip_id, slot: row.slot, date: row.date });
    setStopLoading(true);
    try {
      const res = await fetchStopDetail(row.trip_id);
      setStopData(res.data);
    } catch {
      setStopData(null);
    } finally {
      setStopLoading(false);
    }
  };

  if (loading) return <div className="loading">Loading slot data...</div>;
  if (error) return <div className="error">Error: {error}</div>;

  return (
    <div className="slot-view">
      <div className="slot-header">
        <button className="back-btn" onClick={onBack}>Back to Routes</button>
        <h3>{routeName}</h3>
        <span className="slot-subtitle">{slotSummary.length} slots, {dates.length} days</span>
      </div>

      {/* Slot Summary Table */}
      <div className="slot-table-wrapper">
        <table className="slot-table">
          <thead>
            <tr>
              <th>Slot</th>
              <th>Trips</th>
              <th>Bookings / Attempted / Validated</th>
              <th>On Time %</th>
              <th>Before Time %</th>
              <th>Delayed %</th>
              <th>Avg Delay (min)</th>
              <th>Sched. TT</th>
              <th>Actual TT</th>
              <th>Excess TT</th>
              <th>SSK %</th>
              <th>Cancelled</th>
              <th>Rescheduled</th>
            </tr>
          </thead>
          <tbody>
            {slotSummary.map((s) => (
              <>
                <tr
                  key={s.slot}
                  className="slot-summary-row"
                  onClick={() => setExpandedSlot(expandedSlot === s.slot ? null : s.slot)}
                  style={{ cursor: "pointer" }}
                >
                  <td className="slot-label">
                    <span className="slot-expand">{expandedSlot === s.slot ? "▼" : "▶"}</span>
                    {s.slot}
                  </td>
                  <td>{s.numTrips}</td>
                  <td>{s.totalBookings.toLocaleString()} / {s.totalAttempted || 0} / {s.totalValidated || 0}</td>
                  <td style={{ backgroundColor: cellColor(Number(s.onTimePct)) }}>
                    {s.onTimePct != null ? `${s.onTimePct}%` : "—"}
                  </td>
                  <td className={Number(s.beforeTimePct) > 5 ? "cell-bad" : ""}>
                    {s.beforeTimePct != null ? <>{s.beforeTimePct}% <span className="pax-count">({Math.round(s.beforeTimePct * s.totalBookings / 100)})</span></> : "—"}
                  </td>
                  <td className={Number(s.delayedPct) > 10 ? "cell-bad" : ""}>
                    {s.delayedPct != null ? <>{s.delayedPct}% <span className="pax-count">({Math.round(s.delayedPct * s.totalBookings / 100)})</span></> : "—"}
                  </td>
                  <td className={Number(s.avgDelay) > 10 ? "cell-bad" : Number(s.avgDelay) > 5 ? "cell-warn" : ""}>
                    {s.avgDelay != null ? `${s.avgDelay}` : "—"}
                  </td>
                  <td>{s.schedTT != null ? `${s.schedTT} min` : "—"}</td>
                  <td>{s.actualTT != null ? `${s.actualTT} min` : "—"}</td>
                  <td className={Number(s.excessTT) > 5 ? "cell-bad" : Number(s.excessTT) < -5 ? "cell-good" : ""}>
                    {s.excessTT != null ? `${Number(s.excessTT) > 0 ? "+" : ""}${s.excessTT} min` : "—"}
                  </td>
                  <td>{s.sskPct != null ? `${s.sskPct}%` : "—"}</td>
                  <td className={s.cancelled > 0 ? "cell-bad" : ""}>{s.cancelled}</td>
                  <td className={s.rescheduled > 0 ? "cell-warn" : ""}>{s.rescheduled}</td>
                </tr>

                {/* Expanded date-wise rows */}
                {expandedSlot === s.slot && (
                  <tr key={`${s.slot}-dates`}>
                    <td colSpan={13} style={{ padding: 0 }}>
                      <div className="slot-date-expand">
                        <table className="slot-date-table">
                          <thead>
                            <tr>
                              <th>Date</th>
                              <th>Trip ID</th>
                              <th>Bookings / Attempted / Validated</th>
                              <th>On Time %</th>
                              <th>Before Time %</th>
                              <th>Delayed %</th>
                              <th>Avg Delay</th>
                              <th>Sched. TT</th>
                              <th>Actual TT</th>
                              <th>Excess TT</th>
                              <th>SSK %</th>
                                              <th>Cancelled</th>
                              <th>Rescheduled</th>
                            </tr>
                          </thead>
                          <tbody>
                            {dates.map((date) => {
                              const row = dateLookup[`${s.slot}|${date}`];
                              if (!row) return null;
                              const otPct = row.total_stops_excl_gps > 0
                                ? (row.on_time_stops / row.total_stops_excl_gps * 100).toFixed(1) : null;
                              const dlPct = row.total_stops > 0
                                ? (row.delayed_stops / row.total_stops * 100).toFixed(1) : null;
                              const btPct = row.total_stops > 0
                                ? (row.before_time_stops / row.total_stops * 100).toFixed(1) : null;
                              return (
                                <tr
                                  key={date}
                                  className="slot-date-row"
                                  onClick={() => handleCellClick(row)}
                                  style={{ cursor: "pointer" }}
                                >
                                  <td>{date}</td>
                                  <td className="trip-id-cell">{row.trip_id}</td>
                                  <td>{(row.bookings || 0).toLocaleString()} / {row.attempted_bookings || 0} / {row.validated_bookings || 0}</td>
                                  <td style={{ backgroundColor: cellColor(Number(otPct)) }}>
                                    {otPct != null ? `${otPct}%` : "—"}
                                  </td>
                                  <td className={Number(btPct) > 5 ? "cell-bad" : ""}>
                                    {btPct != null ? <>{btPct}% <span className="pax-count">({Math.round(btPct * (row.bookings || 0) / 100)})</span></> : "—"}
                                  </td>
                                  <td className={Number(dlPct) > 10 ? "cell-bad" : ""}>
                                    {dlPct != null ? <>{dlPct}% <span className="pax-count">({Math.round(dlPct * (row.bookings || 0) / 100)})</span></> : "—"}
                                  </td>
                                  <td>{row.avg_delay_min != null ? `${row.avg_delay_min}` : "—"}</td>
                                  <td>{row.scheduled_tt_min != null ? `${row.scheduled_tt_min} min` : "—"}</td>
                                  <td>{row.actual_tt_min != null ? `${row.actual_tt_min} min` : "—"}</td>
                                  <td className={row.excess_tt_min > 5 ? "cell-bad" : row.excess_tt_min < -5 ? "cell-good" : ""}>
                                    {row.excess_tt_min != null ? `${row.excess_tt_min > 0 ? "+" : ""}${row.excess_tt_min} min` : "—"}
                                  </td>
                                  <td>{row.ssk_pct != null ? `${row.ssk_pct}%` : "—"}</td>
                                  <td className={(row.system_cancelled || 0) + (row.user_cancelled || 0) > 0 ? "cell-bad" : ""}>
                                    {(row.system_cancelled || 0) + (row.user_cancelled || 0)}
                                  </td>
                                  <td className={(row.system_rescheduled || 0) + (row.user_rescheduled || 0) > 0 ? "cell-warn" : ""}>
                                    {(row.system_rescheduled || 0) + (row.user_rescheduled || 0)}
                                  </td>
                                </tr>
                              );
                            })}
                          </tbody>
                        </table>
                      </div>
                    </td>
                  </tr>
                )}
              </>
            ))}
          </tbody>
        </table>
      </div>

      <div className="slot-legend">
        <span><span className="legend-box" style={{ background: "#dcfce7" }}></span> 90%+</span>
        <span><span className="legend-box" style={{ background: "#fef9c3" }}></span> 70-90%</span>
        <span><span className="legend-box" style={{ background: "#fed7aa" }}></span> 50-70%</span>
        <span><span className="legend-box" style={{ background: "#fecaca" }}></span> &lt;50%</span>
      </div>

      {stopLoading && <div className="loading">Loading stop details...</div>}
      {selectedTrip && stopData && (
        <>
          <StopView
            data={stopData}
            slot={selectedTrip.slot}
            date={selectedTrip.date}
            tripId={selectedTrip.tripId}
            onClose={() => { setSelectedTrip(null); setStopData(null); }}
          />
          <SurveySection
            startDate={startDate}
            endDate={endDate}
            tripId={selectedTrip.tripId}
          />
        </>
      )}
    </div>
  );
}
