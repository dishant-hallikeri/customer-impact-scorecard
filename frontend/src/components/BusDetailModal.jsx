import { useState, useEffect, useRef } from "react";
import { createBus, updateBus, fetchBusHistory } from "../api/client";
import { BUS_STATUS_OPTIONS } from "../constants/opsPlan";
import { useToast } from "./shared/Toast";

const TYPES = ["Switch", "JBM", "Diesel", "Diesel New"];

export default function BusDetailModal({ bus, onClose, onUpdate }) {
  const isNew = !bus;
  const [form, setForm] = useState(
    bus || {
      bus_number: "", bus_type: "", operator: "", night_halt: "",
      charging_station: "", parking_station: "", status: "Ops",
      night_soc: "", charging_location: "", charging_time_mins: "",
    }
  );
  const [history, setHistory] = useState([]);
  const [saving, setSaving] = useState(false);
  const [tab, setTab] = useState("details");
  const { showSuccess, showError } = useToast();
  const modalRef = useRef(null);

  // Close on Escape key
  useEffect(() => {
    const handleKeyDown = (e) => { if (e.key === "Escape") onClose(); };
    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [onClose]);

  // Auto-focus modal on mount
  useEffect(() => {
    modalRef.current?.focus();
  }, []);

  useEffect(() => {
    if (bus?.id) {
      fetchBusHistory(bus.id).then((d) => setHistory(d.history || [])).catch(() => {});
    }
  }, [bus]);

  const handleSave = async () => {
    setSaving(true);
    try {
      if (isNew) {
        await createBus(form);
        showSuccess("Bus added");
      } else {
        await updateBus(bus.id, form);
        showSuccess("Bus updated");
      }
      onUpdate();
    } catch (err) {
      showError(err.response?.data?.detail || err.message);
    } finally {
      setSaving(false);
    }
  };

  const set = (k, v) => setForm((f) => ({ ...f, [k]: v }));

  return (
    <div className="modal-overlay" onClick={onClose} role="dialog" aria-modal="true" aria-label={isNew ? "Add New Bus" : `Bus ${bus.bus_number}`}>
      <div className="modal-content modal-wide" onClick={(e) => e.stopPropagation()} ref={modalRef} tabIndex={-1}>
        <div className="modal-header">
          <h3>{isNew ? "Add New Bus" : `Bus ${bus.bus_number}`}</h3>
          <button className="modal-close" onClick={onClose} aria-label="Close dialog">&times;</button>
        </div>

        {!isNew && (
          <div className="modal-tabs">
            <button className={`tab${tab === "details" ? " active" : ""}`} onClick={() => setTab("details")}>Details</button>
            <button className={`tab${tab === "history" ? " active" : ""}`} onClick={() => setTab("history")}>Status History</button>
          </div>
        )}

        <div className="modal-body">
          {tab === "details" && (
            <div className="form-grid">
              <label>
                Bus Number
                <input value={form.bus_number} onChange={(e) => set("bus_number", e.target.value)} />
              </label>
              <label>
                Type
                <select value={form.bus_type || ""} onChange={(e) => set("bus_type", e.target.value)}>
                  <option value="">Select</option>
                  {TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
                </select>
              </label>
              <label>
                Operator
                <input value={form.operator || ""} onChange={(e) => set("operator", e.target.value)} />
              </label>
              <label>
                Status
                <select value={form.status} onChange={(e) => set("status", e.target.value)}>
                  {BUS_STATUS_OPTIONS.map((s) => <option key={s} value={s}>{s}</option>)}
                </select>
              </label>
              <label>
                Night Halt
                <input value={form.night_halt || ""} onChange={(e) => set("night_halt", e.target.value)} />
              </label>
              <label>
                Charging Station
                <input value={form.charging_station || ""} onChange={(e) => set("charging_station", e.target.value)} />
              </label>
              <label>
                Parking Station
                <input value={form.parking_station || ""} onChange={(e) => set("parking_station", e.target.value)} />
              </label>
              <label>
                Charging Location
                <input value={form.charging_location || ""} onChange={(e) => set("charging_location", e.target.value)} />
              </label>
              <label>
                Charging Time (mins)
                <input type="number" value={form.charging_time_mins || ""} onChange={(e) => set("charging_time_mins", e.target.value ? parseInt(e.target.value) : null)} />
              </label>
              {(form.bus_type === "Switch" || form.bus_type === "JBM") && (
                <label>
                  Night SOC (%)
                  <input type="number" value={form.night_soc || ""} onChange={(e) => set("night_soc", e.target.value ? parseFloat(e.target.value) : null)} />
                </label>
              )}
            </div>
          )}

          {tab === "history" && (
            <div className="bus-history">
              {history.length === 0 ? (
                <p style={{ color: "var(--color-text-light)" }}>No status history yet.</p>
              ) : (
                <div className="history-timeline">
                  {history.map((h) => (
                    <div key={h.id} className="history-item">
                      <div className="history-dot" />
                      <div className="history-content">
                        <span className={`status-badge status-${h.status.toLowerCase().replace(" ", "-")}`}>{h.status}</span>
                        {h.notes && <span className="history-notes">{h.notes}</span>}
                        <span className="history-date">{new Date(h.created_at).toLocaleString()}</span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>

        <div className="modal-actions">
          <button className="btn-secondary" onClick={onClose}>Cancel</button>
          {tab === "details" && (
            <button className="btn-primary" onClick={handleSave} disabled={saving || !form.bus_number}>
              {saving ? "Saving..." : isNew ? "Add Bus" : "Save Changes"}
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
