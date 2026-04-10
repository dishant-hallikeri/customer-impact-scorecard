// ── Roster Status ──
export const STATUS_OPTIONS = [
  { value: "", label: "All" },
  { value: "active", label: "Active" },
  { value: "draft", label: "Draft" },
  { value: "archived", label: "Archived" },
];

// CSS classes used for status badges — colors defined in App.css
export const STATUS_COLORS = {
  active: "badge-success",
  draft: "badge-warning",
  archived: "badge-muted",
};

// ── Roster Type ──
export const ROSTER_TYPES = [
  { value: "", label: "All Types" },
  { value: "weekday", label: "Weekday" },
  { value: "saturday_135", label: "1/3/5 Sat" },
  { value: "saturday_24", label: "2/4 Sat" },
  { value: "sunday", label: "Sunday" },
  { value: "holiday", label: "Holiday" },
  { value: "adhoc", label: "Ad-hoc" },
];

// CSS classes for roster type badges
export const TYPE_CLASSES = {
  weekday: "badge-type-weekday",
  saturday_135: "badge-type-sat135",
  saturday_24: "badge-type-sat24",
  sunday: "badge-type-sunday",
  holiday: "badge-type-holiday",
  adhoc: "badge-type-adhoc",
};

export const TYPE_LABELS = {
  weekday: "Weekday",
  saturday_135: "1/3/5 Sat",
  saturday_24: "2/4 Sat",
  sunday: "Sunday",
  holiday: "Holiday",
  adhoc: "Ad-hoc",
};

// ── Plan Type ──
export const PLAN_TYPES = ["Ops", "Non Ops", "Buffer", "Dead", "Maint Non Ops", "ITMS Non Ops"];

// CSS classes for plan badges
export const PLAN_CLASSES = {
  Ops: "badge-success",
  "Non Ops": "badge-muted",
  Buffer: "badge-info",
  Dead: "badge-muted",
  "Maint Non Ops": "badge-warning",
  "ITMS Non Ops": "badge-info",
  "Non Ops (Shortage)": "badge-danger",
  "ITMS NON Ops": "badge-info",
};

// ── Day Type ──
export const DAY_TYPE_LABELS = {
  weekday: "Weekday",
  saturday_135: "1/3/5 Saturday",
  saturday_24: "2/4 Saturday",
  sunday: "Sunday",
  holiday: "Holiday",
};

export const DAY_TYPE_CLASSES = {
  weekday: "badge-type-weekday",
  saturday_135: "badge-type-sat135",
  saturday_24: "badge-type-sat24",
  sunday: "badge-type-sunday",
  holiday: "badge-type-holiday",
};

// ── Bus Status ──
export const BUS_STATUS_OPTIONS = ["Ops", "Maintenance", "Breakdown", "Held Up"];

export const BUS_STATUS_CLASSES = {
  Ops: "badge-success",
  Maintenance: "badge-warning",
  Breakdown: "badge-danger",
  "Held Up": "badge-info",
};

// ── Roster Status (for toggles) ──
export const ROSTER_STATUS_LIST = ["active", "draft", "archived"];

// ── Roster type options (without "All") ──
export const ROSTER_TYPE_OPTIONS = [
  { value: "weekday", label: "Weekday" },
  { value: "saturday_135", label: "1/3/5 Sat" },
  { value: "saturday_24", label: "2/4 Sat" },
  { value: "sunday", label: "Sunday" },
  { value: "holiday", label: "Holiday" },
  { value: "adhoc", label: "Ad-hoc" },
];
