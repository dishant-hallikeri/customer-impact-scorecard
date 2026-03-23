import { useState, useMemo } from "react";
import { createPortal } from "react-dom";

const CATEGORIES = ["Long", "Short", "Unknown"];

export default function RouteSelector({ routes, selected, onSave, onClose }) {
  const [selectedIds, setSelectedIds] = useState(new Set(selected));
  const [search, setSearch] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("All");

  const filtered = useMemo(() => {
    let list = routes;
    if (categoryFilter !== "All") {
      list = list.filter((r) => r.LENGTH_CATEGORY === categoryFilter);
    }
    if (search.trim()) {
      const q = search.toLowerCase();
      list = list.filter(
        (r) =>
          (r.ROUTE_NAME || "").toLowerCase().includes(q) ||
          (r.ROUTE_NUMBER || "").toLowerCase().includes(q)
      );
    }
    return list;
  }, [routes, categoryFilter, search]);

  const toggle = (id) => {
    const next = new Set(selectedIds);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    setSelectedIds(next);
  };

  const selectAllVisible = () => {
    const next = new Set(selectedIds);
    filtered.forEach((r) => next.add(r.ROUTE_ID));
    setSelectedIds(next);
  };

  const deselectAllVisible = () => {
    const visibleIds = new Set(filtered.map((r) => r.ROUTE_ID));
    const next = new Set([...selectedIds].filter((id) => !visibleIds.has(id)));
    setSelectedIds(next);
  };

  const selectByCategory = (cat) => {
    const next = new Set(selectedIds);
    routes.filter((r) => r.LENGTH_CATEGORY === cat).forEach((r) => next.add(r.ROUTE_ID));
    setSelectedIds(next);
  };

  const handleSave = () => {
    const ids = [...selectedIds];
    localStorage.setItem("selectedRouteIds", JSON.stringify(ids));
    onSave(ids);
  };

  return createPortal(
    <div className="route-selector-overlay" onClick={onClose}>
      <div className="route-selector-modal" onClick={(e) => e.stopPropagation()}>
        <div className="rs-header">
          <h3>Select Routes</h3>
          <span className="rs-count">{selectedIds.size} selected</span>
        </div>

        <div className="rs-controls">
          <input
            type="text"
            placeholder="Search routes..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <div className="rs-category-btns">
            {["All", ...CATEGORIES].map((cat) => (
              <button
                key={cat}
                className={categoryFilter === cat ? "active" : ""}
                onClick={() => setCategoryFilter(cat)}
              >
                {cat}
              </button>
            ))}
          </div>
          <div className="rs-bulk-btns">
            <button onClick={selectAllVisible}>Select All Visible</button>
            <button onClick={deselectAllVisible}>Deselect All Visible</button>
            <button onClick={() => selectByCategory("Long")}>Select All Long</button>
            <button onClick={() => setSelectedIds(new Set())}>Clear All</button>
          </div>
        </div>

        <div className="rs-list">
          {filtered.map((r) => (
            <label key={r.ROUTE_ID} className="rs-item">
              <input
                type="checkbox"
                checked={selectedIds.has(r.ROUTE_ID)}
                onChange={() => toggle(r.ROUTE_ID)}
              />
              <span className={`rs-cat rs-cat-${(r.LENGTH_CATEGORY || "unknown").toLowerCase()}`}>
                {r.LENGTH_CATEGORY || "?"}
              </span>
              <span className="rs-route-name">
                {r.ROUTE_NUMBER} — {r.ROUTE_NAME}
              </span>
            </label>
          ))}
        </div>

        <div className="rs-footer">
          <button className="rs-cancel" onClick={onClose}>Cancel</button>
          <button className="rs-save" onClick={handleSave}>Save Selection</button>
        </div>
      </div>
    </div>,
    document.body
  );
}
