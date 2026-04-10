import { useState, useMemo } from "react";

export default function useSortableTable(data, defaultKey = null, defaultDir = "asc") {
  const [sortBy, setSortBy] = useState(defaultKey);
  const [sortDir, setSortDir] = useState(defaultDir);

  const toggleSort = (key) => {
    if (sortBy === key) {
      setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    } else {
      setSortBy(key);
      setSortDir("asc");
    }
  };

  const sorted = useMemo(() => {
    if (!sortBy || !data?.length) return data || [];
    return [...data].sort((a, b) => {
      let av = a[sortBy];
      let bv = b[sortBy];
      if (av == null) return 1;
      if (bv == null) return -1;
      if (typeof av === "number" && typeof bv === "number") {
        return sortDir === "asc" ? av - bv : bv - av;
      }
      av = String(av).toLowerCase();
      bv = String(bv).toLowerCase();
      if (av < bv) return sortDir === "asc" ? -1 : 1;
      if (av > bv) return sortDir === "asc" ? 1 : -1;
      return 0;
    });
  }, [data, sortBy, sortDir]);

  const SortHeader = ({ column, label }) => (
    <th onClick={() => toggleSort(column)} style={{ cursor: "pointer", userSelect: "none" }}>
      {label} {sortBy === column ? (sortDir === "asc" ? "\u25B2" : "\u25BC") : ""}
    </th>
  );

  return { sorted, sortBy, sortDir, toggleSort, SortHeader };
}
