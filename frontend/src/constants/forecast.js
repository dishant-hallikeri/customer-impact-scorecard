export const CATEGORY_LABELS = {
  long_peak: "Long Peak",
  short_peak: "Short Peak",
  short_offpeak: "Short Off Peak",
  short_weekends: "Short Weekends",
};

export const ALL_CATEGORIES = Object.keys(CATEGORY_LABELS);

export const METRICS = [
  { key: "ssk_pct", label: "SSK %", format: "pct" },
  { key: "fare_per_km_ex_gst", label: "Fare Per KM Ex GST", format: "currency" },
  { key: "km_per_bus_per_day", label: "KM / Bus / Day", format: "decimal" },
  { key: "bus_count", label: "# Buses (Avg/Day)", format: "decimal" },
];
