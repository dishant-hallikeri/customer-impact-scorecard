import { useState, useEffect } from "react";
import { fetchRoutes } from "../api/client";
import RouteSelector from "./RouteSelector";

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const TIME_SLOTS = ["Morning", "Afternoon", "Evening"];
const HOURS = Array.from({ length: 24 }, (_, i) => i);

export default function Filters({ filters, onChange, onApply }) {
  const [routes, setRoutes] = useState([]);
  const [showRouteSelector, setShowRouteSelector] = useState(false);

  useEffect(() => {
    fetchRoutes().then(setRoutes).catch(() => setRoutes([]));
  }, []);

  const update = (key, value) => {
    onChange({ ...filters, [key]: value });
  };

  const selectedCount = filters.routeIds ? filters.routeIds.length : 0;

  return (
    <div className="filters">
      <div className="filter-row">
        <div className="filter-group">
          <label>Start Date</label>
          <input
            type="date"
            value={filters.startDate}
            onChange={(e) => update("startDate", e.target.value)}
          />
        </div>
        <div className="filter-group">
          <label>End Date</label>
          <input
            type="date"
            value={filters.endDate}
            onChange={(e) => update("endDate", e.target.value)}
          />
        </div>
        <div className="filter-group">
          <label>Routes</label>
          <button
            className="route-selector-btn"
            onClick={() => setShowRouteSelector(true)}
          >
            {selectedCount > 0 ? `${selectedCount} routes selected` : "All Routes"}
          </button>
        </div>
        <div className="filter-group">
          <label>Day Type</label>
          <select
            value={filters.dayType || ""}
            onChange={(e) => update("dayType", e.target.value || null)}
          >
            <option value="">All</option>
            <option value="Weekday">Weekday</option>
            <option value="Weekend">Weekend</option>
          </select>
        </div>
        <div className="filter-group">
          <label>Day of Week</label>
          <select
            value={filters.dayOfWeek || ""}
            onChange={(e) => update("dayOfWeek", e.target.value || null)}
          >
            <option value="">All</option>
            {DAYS.map((d) => (
              <option key={d} value={d}>{d}</option>
            ))}
          </select>
        </div>
        <div className="filter-group">
          <label>Time of Day</label>
          <select
            value={filters.timeOfDay || ""}
            onChange={(e) => update("timeOfDay", e.target.value || null)}
          >
            <option value="">All</option>
            {TIME_SLOTS.map((t) => (
              <option key={t} value={t}>{t}</option>
            ))}
          </select>
        </div>
        <div className="filter-group">
          <label>Hour</label>
          <select
            value={filters.hour ?? ""}
            onChange={(e) =>
              update("hour", e.target.value === "" ? null : Number(e.target.value))
            }
          >
            <option value="">All</option>
            {HOURS.map((h) => (
              <option key={h} value={h}>
                {String(h).padStart(2, "0")}:00
              </option>
            ))}
          </select>
        </div>
        <div className="filter-group filter-apply">
          <button onClick={onApply}>Apply</button>
        </div>
      </div>

      {showRouteSelector && (
        <RouteSelector
          routes={routes}
          selected={filters.routeIds || []}
          onSave={(ids) => {
            update("routeIds", ids);
            setShowRouteSelector(false);
          }}
          onClose={() => setShowRouteSelector(false)}
        />
      )}
    </div>
  );
}
