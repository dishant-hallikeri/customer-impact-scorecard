import { useState, useEffect } from "react";
import { fetchAttendance, fetchAttendanceSummary, fetchDrivers, saveAttendance, updateAttendance } from "../api/client";
import { todayStr } from "../utils/format";
import SummaryCards from "./shared/SummaryCards";
import { useToast } from "./shared/Toast";

export default function AttendanceView() {
  const [date, setDate] = useState(todayStr());
  const [attendance, setAttendance] = useState([]);
  const [drivers, setDrivers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [summaryRange, setSummaryRange] = useState(null);
  const [marking, setMarking] = useState(false);
  const { showSuccess, showError } = useToast();

  const load = async () => {
    setLoading(true);
    try {
      const [attData, drvData] = await Promise.all([
        fetchAttendance(date),
        fetchDrivers(),
      ]);
      setAttendance(attData.attendance || []);
      setDrivers(drvData.drivers || []);

      const weekStart = new Date(date);
      weekStart.setDate(weekStart.getDate() - 6);
      const summaryData = await fetchAttendanceSummary(
        weekStart.toISOString().slice(0, 10),
        date
      );
      setSummaryRange(summaryData.summary || []);
    } catch {
      showError("Failed to load attendance");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, [date]);

  const markedIds = new Set(attendance.map((a) => a.driver_id));
  const unmarkedDrivers = drivers.filter((d) => !markedIds.has(d.id));

  const handleBulkMark = async (status) => {
    if (unmarkedDrivers.length === 0) return;
    setMarking(true);
    try {
      await saveAttendance(
        unmarkedDrivers.map((d) => ({
          driver_id: d.id,
          date,
          shift: "First",
          status,
        }))
      );
      showSuccess(`Marked ${unmarkedDrivers.length} drivers as ${status}`);
      load();
    } catch {
      showError("Failed to mark attendance");
    } finally {
      setMarking(false);
    }
  };

  const handleToggle = async (record, newStatus) => {
    try {
      await updateAttendance(record.id, { ...record, status: newStatus });
      load();
    } catch { showError("Failed to update attendance"); }
  };

  const handleShiftChange = async (record, newShift) => {
    try {
      await updateAttendance(record.id, { ...record, shift: newShift });
      load();
    } catch { showError("Failed to update shift"); }
  };

  const todaySummary = summaryRange?.find((s) => s.date === date) || {
    present: 0, absent: 0, on_leave: 0, total: 0,
  };

  if (loading) return <div className="loading">Loading attendance...</div>;

  return (
    <div className="attendance-view">
      <div className="attendance-controls">
        <input type="date" value={date} onChange={(e) => setDate(e.target.value)} className="ops-date-input" />
        {unmarkedDrivers.length > 0 && (
          <div className="attendance-quick-actions">
            <span className="muted-text">{unmarkedDrivers.length} drivers unmarked</span>
            <button className="btn-sm btn-success" onClick={() => handleBulkMark("Present")} disabled={marking}>
              Mark All Present
            </button>
            <button className="btn-sm btn-danger" onClick={() => handleBulkMark("Absent")} disabled={marking}>
              Mark All Absent
            </button>
          </div>
        )}
      </div>

      <SummaryCards items={[
        { label: "Total Drivers", value: drivers.length },
        { label: "Present", value: todaySummary.present },
        { label: "Absent", value: todaySummary.absent },
        { label: "On Leave", value: todaySummary.on_leave },
      ]} />

      <div className="table-wrapper">
        <table className="data-table">
          <thead>
            <tr>
              <th>Driver</th>
              <th>Mobile</th>
              <th>Shift</th>
              <th>Status</th>
              <th>Steering Duty</th>
              <th>Driver Seq</th>
            </tr>
          </thead>
          <tbody>
            {attendance.map((a) => (
              <tr key={a.id}>
                <td>{a.driver_name}</td>
                <td>{a.driver_mobile || "-"}</td>
                <td>
                  <select
                    value={a.shift || ""}
                    onChange={(e) => handleShiftChange(a, e.target.value)}
                    className="ops-select-sm"
                  >
                    <option value="">-</option>
                    <option value="First">First</option>
                    <option value="Second">Second</option>
                  </select>
                </td>
                <td>
                  <select
                    value={a.status}
                    onChange={(e) => handleToggle(a, e.target.value)}
                    className={`status-select status-${a.status.toLowerCase()}`}
                  >
                    <option value="Present">Present</option>
                    <option value="Absent">Absent</option>
                    <option value="Leave">Leave</option>
                  </select>
                </td>
                <td>{a.steering_duty || "-"}</td>
                <td>{a.driver_seq || "-"}</td>
              </tr>
            ))}
            {attendance.length === 0 && (
              <tr><td colSpan={6} style={{ textAlign: "center", color: "var(--color-text-light)" }}>
                No attendance records for {date}
              </td></tr>
            )}
          </tbody>
        </table>
      </div>

      {/* Weekly trend */}
      {summaryRange && summaryRange.length > 0 && (
        <div className="attendance-trend">
          <h4>7-Day Attendance Trend</h4>
          <div className="trend-grid">
            {summaryRange.map((day) => {
              const pct = day.total > 0 ? Math.round((day.present / day.total) * 100) : 0;
              return (
                <div key={day.date} className="trend-day">
                  <div className="trend-bar-bg">
                    <div className="trend-bar-fill" style={{ height: `${pct}%` }} />
                  </div>
                  <span className="trend-label">{new Date(day.date + "T00:00").toLocaleDateString("en", { weekday: "short" })}</span>
                  <span className="trend-pct">{pct}%</span>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
