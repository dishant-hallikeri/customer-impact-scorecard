import { useState, useEffect } from "react";
import { updateTrip, deleteTrip, addTrip, updateRoster, fetchRosterMetrics } from "../api/client";
import { ROSTER_STATUS_LIST, ROSTER_TYPE_OPTIONS } from "../constants/opsPlan";
import { formatKm, displayValue } from "../utils/format";
import { useToast } from "./shared/Toast";

export default function RosterDetailPanel({ roster, buses = [], drivers = [], onClose, onUpdate }) {
  const trips = roster.trips || [];
  const [editing, setEditing] = useState(null);
  const [editForm, setEditForm] = useState({});
  const [adding, setAdding] = useState(false);
  const [metrics, setMetrics] = useState(null);
  const [rosterForm, setRosterForm] = useState({
    status: roster.status || "active",
    roster_type: roster.roster_type || "weekday",
    label: roster.label || "",
    night_halt: roster.night_halt || "",
    charging_location: roster.charging_location || "",
    charging_time_mins: roster.charging_time_mins || "",
    charging_window: roster.charging_window || "",
    effective_from: roster.effective_from || "",
    effective_until: roster.effective_until || "",
    notes: roster.notes || "",
  });
  const [rosterDirty, setRosterDirty] = useState(false);
  const [newTrip, setNewTrip] = useState({
    trip_number: "", route_name: "", start_point: "", end_point: "",
    start_time: "", end_time: "", travel_time_mins: "", km_running: "",
    dead_km: "", total_km: "", halt_time_mins: "", total_halt_mins: "", next_available: "",
  });
  const { showSuccess, showError } = useToast();

  // Close on Escape key
  useEffect(() => {
    const handleKeyDown = (e) => { if (e.key === "Escape") onClose(); };
    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [onClose]);

  useEffect(() => {
    fetchRosterMetrics(roster.id).then(setMetrics).catch(() => {});
  }, [roster.id]);

  const updateRosterField = (field, value) => {
    setRosterForm((f) => ({ ...f, [field]: value }));
    setRosterDirty(true);
  };

  const saveRosterProps = async () => {
    try {
      await updateRoster(roster.id, {
        ...roster,
        ...rosterForm,
        charging_time_mins: rosterForm.charging_time_mins ? parseInt(rosterForm.charging_time_mins) : null,
        effective_from: rosterForm.effective_from || null,
        effective_until: rosterForm.effective_until || null,
      });
      setRosterDirty(false);
      showSuccess("Roster updated");
      onUpdate();
    } catch { showError("Failed to save roster"); }
  };

  const startEdit = (trip) => {
    setEditing(trip.id);
    setEditForm({ ...trip });
  };

  const saveEdit = async () => {
    try {
      await updateTrip(editing, editForm);
      setEditing(null);
      showSuccess("Trip updated");
      onUpdate();
    } catch { showError("Failed to save trip"); }
  };

  const handleDeleteTrip = async (tripId) => {
    if (!confirm("Delete this trip?")) return;
    try {
      await deleteTrip(tripId);
      showSuccess("Trip deleted");
      onUpdate();
    } catch { showError("Failed to delete trip"); }
  };

  const handleAddTrip = async () => {
    try {
      await addTrip(roster.id, {
        ...newTrip,
        travel_time_mins: newTrip.travel_time_mins ? parseInt(newTrip.travel_time_mins) : null,
        km_running: newTrip.km_running ? parseFloat(newTrip.km_running) : null,
        dead_km: newTrip.dead_km ? parseFloat(newTrip.dead_km) : null,
        total_km: newTrip.total_km ? parseFloat(newTrip.total_km) : null,
        halt_time_mins: newTrip.halt_time_mins ? parseInt(newTrip.halt_time_mins) : null,
        total_halt_mins: newTrip.total_halt_mins ? parseInt(newTrip.total_halt_mins) : null,
      });
      setAdding(false);
      setNewTrip({
        trip_number: "", route_name: "", start_point: "", end_point: "",
        start_time: "", end_time: "", travel_time_mins: "", km_running: "",
        dead_km: "", total_km: "", halt_time_mins: "", total_halt_mins: "", next_available: "",
      });
      showSuccess("Trip added");
      onUpdate();
    } catch { showError("Failed to add trip"); }
  };

  // Timeline helpers
  const timeToMinutes = (t) => {
    if (!t) return null;
    const [h, m] = t.split(":").map(Number);
    return h * 60 + (m || 0);
  };
  const timelineStart = 300; // 5:00
  const timelineEnd = 1440; // 24:00
  const timelineRange = timelineEnd - timelineStart;

  return (
    <div className="roster-detail-panel roster-editor">
      <div className="detail-panel-header">
        <div>
          <h3>Roster #{roster.roster_number}</h3>
          <div className="detail-meta">
            <span>{roster.bus_number || "No bus"} &middot; {roster.bus_type || ""}</span>
            <span>{roster.driver_name || "No driver"}</span>
          </div>
        </div>
        <div className="header-actions">
          {rosterDirty && (
            <button className="btn-sm btn-primary" onClick={saveRosterProps}>Save Changes</button>
          )}
          <button className="modal-close" onClick={onClose} aria-label="Close roster panel">&times;</button>
        </div>
      </div>

      {/* Status + Type Controls */}
      <div className="editor-status-row">
        <div className="status-toggles">
          {ROSTER_STATUS_LIST.map((s) => (
            <button
              key={s}
              className={`status-toggle${rosterForm.status === s ? ` active-${s}` : ""}`}
              onClick={() => updateRosterField("status", s)}
            >
              {s}
            </button>
          ))}
        </div>
        <select
          value={rosterForm.roster_type}
          onChange={(e) => updateRosterField("roster_type", e.target.value)}
          className="ops-select"
        >
          {ROSTER_TYPE_OPTIONS.map((t) => (
            <option key={t.value} value={t.value}>{t.label}</option>
          ))}
        </select>
      </div>

      {/* Properties */}
      <div className="editor-props-grid">
        <div className="prop-group">
          <label>Label</label>
          <input
            value={rosterForm.label}
            onChange={(e) => updateRosterField("label", e.target.value)}
            placeholder="e.g. Kharghar-Colaba Weekday"
          />
        </div>
        <div className="prop-group">
          <label>Night Halt</label>
          <input
            value={rosterForm.night_halt}
            onChange={(e) => updateRosterField("night_halt", e.target.value)}
            placeholder="Location"
          />
        </div>
        <div className="prop-group">
          <label>Effective From</label>
          <input
            type="date"
            value={rosterForm.effective_from || ""}
            onChange={(e) => updateRosterField("effective_from", e.target.value)}
          />
        </div>
        <div className="prop-group">
          <label>Effective Until</label>
          <input
            type="date"
            value={rosterForm.effective_until || ""}
            onChange={(e) => updateRosterField("effective_until", e.target.value)}
          />
        </div>
      </div>

      {/* Charging Card */}
      <div className="charging-card">
        <h4>Charging</h4>
        <div className="charging-fields">
          <div className="prop-group">
            <label>Location</label>
            <input
              value={rosterForm.charging_location}
              onChange={(e) => updateRosterField("charging_location", e.target.value)}
              placeholder="Depot / Station"
            />
          </div>
          <div className="prop-group">
            <label>Time (mins)</label>
            <input
              type="number"
              value={rosterForm.charging_time_mins}
              onChange={(e) => updateRosterField("charging_time_mins", e.target.value)}
              placeholder="mins"
            />
          </div>
          <div className="prop-group">
            <label>Window</label>
            <input
              value={rosterForm.charging_window}
              onChange={(e) => updateRosterField("charging_window", e.target.value)}
              placeholder="e.g. 11:00-15:30"
            />
          </div>
        </div>
      </div>

      {/* Notes */}
      <div className="prop-group">
        <label>Notes</label>
        <textarea
          value={rosterForm.notes}
          onChange={(e) => updateRosterField("notes", e.target.value)}
          rows={2}
          placeholder="Any notes for this roster..."
        />
      </div>

      {/* Metrics Bar */}
      <div className="detail-summary-row">
        <div className="detail-stat"><span>{metrics?.trip_count || trips.length}</span> Trips</div>
        <div className="detail-stat"><span>{formatKm(metrics?.running_km)}</span> Running KM</div>
        <div className="detail-stat"><span>{formatKm(metrics?.dead_km)}</span> Dead KM</div>
        <div className="detail-stat"><span>{formatKm(metrics?.total_km)}</span> Total KM</div>
        <div className="detail-stat"><span>{metrics?.dead_km_pct || 0}%</span> Dead %</div>
        {metrics?.estimated_duty_hours && (
          <div className="detail-stat"><span>{metrics.estimated_duty_hours}h</span> Duty</div>
        )}
      </div>

      {/* Trip Timeline */}
      {trips.length > 0 && (
        <div className="trip-timeline">
          <div className="timeline-labels">
            {[5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23].map((h) => (
              <span key={h} className="timeline-hour" style={{ left: `${((h * 60 - timelineStart) / timelineRange) * 100}%` }}>
                {h}:00
              </span>
            ))}
          </div>
          <div className="timeline-bar">
            {trips.map((trip) => {
              const start = timeToMinutes(trip.start_time);
              const end = timeToMinutes(trip.end_time);
              if (start === null || end === null) return null;
              const left = ((start - timelineStart) / timelineRange) * 100;
              const width = ((end - start) / timelineRange) * 100;
              if (left < 0 || width <= 0) return null;
              return (
                <div
                  key={trip.id}
                  className="timeline-block"
                  style={{ left: `${left}%`, width: `${Math.max(width, 1)}%` }}
                  title={`${trip.trip_number}: ${trip.route_name} (${trip.start_time}-${trip.end_time})`}
                >
                  <span className="timeline-trip-label">{trip.trip_number}</span>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Trip Cards */}
      <div className="trips-list">
        {trips.map((trip) => (
          <div key={trip.id} className="trip-card">
            {editing === trip.id ? (
              <div className="trip-edit-form">
                <div className="form-row">
                  <input value={editForm.trip_number || ""} onChange={(e) => setEditForm({ ...editForm, trip_number: e.target.value })} placeholder="Trip #" />
                  <input value={editForm.route_name || ""} onChange={(e) => setEditForm({ ...editForm, route_name: e.target.value })} placeholder="Route" />
                  <input value={editForm.start_time || ""} onChange={(e) => setEditForm({ ...editForm, start_time: e.target.value })} placeholder="Start" />
                  <input value={editForm.end_time || ""} onChange={(e) => setEditForm({ ...editForm, end_time: e.target.value })} placeholder="End" />
                </div>
                <div className="form-row">
                  <input value={editForm.start_point || ""} onChange={(e) => setEditForm({ ...editForm, start_point: e.target.value })} placeholder="From" />
                  <input value={editForm.end_point || ""} onChange={(e) => setEditForm({ ...editForm, end_point: e.target.value })} placeholder="To" />
                  <input value={editForm.km_running || ""} onChange={(e) => setEditForm({ ...editForm, km_running: e.target.value })} placeholder="KM" type="number" />
                  <input value={editForm.dead_km || ""} onChange={(e) => setEditForm({ ...editForm, dead_km: e.target.value })} placeholder="Dead KM" type="number" />
                </div>
                <div className="form-actions">
                  <button className="btn-sm btn-primary" onClick={saveEdit}>Save</button>
                  <button className="btn-sm btn-secondary" onClick={() => setEditing(null)}>Cancel</button>
                </div>
              </div>
            ) : (
              <>
                <div className="trip-header">
                  <span className="trip-num">{trip.trip_number}</span>
                  <span className="trip-route">{trip.route_name}</span>
                  <span className="trip-time">{trip.start_time} - {trip.end_time}</span>
                  <div className="trip-actions">
                    <button className="btn-icon" onClick={() => startEdit(trip)} title="Edit">&#9998;</button>
                    <button className="btn-icon btn-danger" onClick={() => handleDeleteTrip(trip.id)} title="Delete">&times;</button>
                  </div>
                </div>
                <div className="trip-details">
                  <span>{trip.start_point} &rarr; {trip.end_point}</span>
                  <span>{trip.km_running || 0} KM run + {trip.dead_km || 0} KM dead = {trip.total_km || 0} KM total</span>
                  <span>Halt: {trip.halt_time_mins || 0} mins | Next: {displayValue(trip.next_available)}</span>
                </div>
              </>
            )}
          </div>
        ))}

        {adding ? (
          <div className="trip-card trip-add-form">
            <div className="form-row">
              <input value={newTrip.trip_number} onChange={(e) => setNewTrip({ ...newTrip, trip_number: e.target.value })} placeholder="Trip # (e.g. T7)" />
              <input value={newTrip.route_name} onChange={(e) => setNewTrip({ ...newTrip, route_name: e.target.value })} placeholder="Route Name" />
              <input value={newTrip.start_time} onChange={(e) => setNewTrip({ ...newTrip, start_time: e.target.value })} placeholder="Start Time" />
              <input value={newTrip.end_time} onChange={(e) => setNewTrip({ ...newTrip, end_time: e.target.value })} placeholder="End Time" />
            </div>
            <div className="form-row">
              <input value={newTrip.start_point} onChange={(e) => setNewTrip({ ...newTrip, start_point: e.target.value })} placeholder="Start Point" />
              <input value={newTrip.end_point} onChange={(e) => setNewTrip({ ...newTrip, end_point: e.target.value })} placeholder="End Point" />
              <input value={newTrip.km_running} onChange={(e) => setNewTrip({ ...newTrip, km_running: e.target.value })} placeholder="KM Running" type="number" />
              <input value={newTrip.total_km} onChange={(e) => setNewTrip({ ...newTrip, total_km: e.target.value })} placeholder="Total KM" type="number" />
            </div>
            <div className="form-actions">
              <button className="btn-sm btn-primary" onClick={handleAddTrip}>Add Trip</button>
              <button className="btn-sm btn-secondary" onClick={() => setAdding(false)}>Cancel</button>
            </div>
          </div>
        ) : (
          <button className="btn-add-trip" onClick={() => setAdding(true)}>+ Add Trip</button>
        )}
      </div>
    </div>
  );
}
