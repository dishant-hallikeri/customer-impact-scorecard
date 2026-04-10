export function formatKm(value) {
  if (value == null || isNaN(value)) return "-";
  return Math.round(value).toLocaleString();
}

export function formatDate(dateStr) {
  if (!dateStr) return "-";
  try {
    const d = new Date(dateStr);
    return d.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
  } catch {
    return dateStr;
  }
}

export function formatTime(timeStr) {
  return timeStr || "-";
}

export function formatPct(numerator, denominator) {
  if (!denominator || denominator === 0) return "0%";
  return ((numerator / denominator) * 100).toFixed(1) + "%";
}

export function displayValue(val, fallback = "-") {
  if (val == null || val === "" || val === "NaN") return fallback;
  return val;
}

export function todayStr() {
  return new Date().toISOString().split("T")[0];
}
