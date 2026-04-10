import axios from "axios";

const API = axios.create({ baseURL: import.meta.env.VITE_API_URL || "http://localhost:8001/api" });

// Attach JWT token to every request
API.interceptors.request.use((config) => {
  const token = localStorage.getItem("auth_token");
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

// On 401, clear token and redirect to login
API.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401) {
      localStorage.removeItem("auth_token");
      localStorage.removeItem("auth_user");
      window.location.reload();
    }
    return Promise.reject(err);
  }
);

export async function fetchScheduleAdherence(filters) {
  const params = {
    start_date: filters.startDate,
    end_date: filters.endDate,
  };
  if (filters.routeIds && filters.routeIds.length > 0)
    params.route_ids = filters.routeIds.join(",");
  if (filters.dayType) params.day_type = filters.dayType;
  if (filters.dayOfWeek) params.day_of_week = filters.dayOfWeek;
  if (filters.timeOfDay) params.time_of_day = filters.timeOfDay;
  if (filters.hour !== null && filters.hour !== undefined && filters.hour !== "")
    params.hour = filters.hour;

  const res = await API.get("/schedule-adherence", { params });
  return res.data;
}

export async function fetchRoutes() {
  const res = await API.get("/schedule-adherence/routes");
  return res.data.routes;
}

export async function fetchSlotAdherence(routeId, startDate, endDate) {
  const res = await API.get(`/schedule-adherence/route/${routeId}/slots`, {
    params: { start_date: startDate, end_date: endDate },
  });
  return res.data;
}

export async function fetchStopDetail(tripId) {
  const res = await API.get(`/schedule-adherence/trip/${tripId}/stops`);
  return res.data;
}

export async function fetchSurvey({ startDate, endDate, routeIds, routeId, tripId, dayType, dayOfWeek, timeOfDay, hour }) {
  const params = { start_date: startDate, end_date: endDate };
  if (tripId) params.trip_id = tripId;
  else if (routeId) params.route_id = routeId;
  else if (routeIds && routeIds.length > 0) params.route_ids = routeIds.join(",");
  if (dayType) params.day_type = dayType;
  if (dayOfWeek) params.day_of_week = dayOfWeek;
  if (timeOfDay) params.time_of_day = timeOfDay;
  if (hour !== null && hour !== undefined && hour !== "") params.hour = hour;
  const res = await API.get("/survey", { params });
  return res.data;
}

export async function fetchTripCancellations(filters) {
  const params = {
    start_date: filters.startDate,
    end_date: filters.endDate,
  };
  if (filters.routeIds && filters.routeIds.length > 0)
    params.route_ids = filters.routeIds.join(",");
  const res = await API.get("/trip-cancellation", { params });
  return res.data;
}

// ── Buswise Metrics ──

export async function fetchBuswiseMetrics(filters) {
  const params = {
    start_date: filters.startDate,
    end_date: filters.endDate,
  };
  if (filters.routeIds && filters.routeIds.length > 0)
    params.route_ids = filters.routeIds.join(",");
  const res = await API.get("/buswise-metrics", { params });
  return res.data;
}

// ── Pass Analytics: Expired Passes ──

export async function fetchExpiredSummary({ startDate, endDate }) {
  const res = await API.get("/pass-analytics/expired/summary", {
    params: { start_date: startDate, end_date: endDate },
  });
  return res.data;
}

export async function fetchExpiredUsers({ startDate, endDate, passType, lifecycle, transitionType, limit = 200, offset = 0 }) {
  const params = { start_date: startDate, end_date: endDate, limit, offset };
  if (passType) params.pass_type = passType;
  if (lifecycle) params.lifecycle = lifecycle;
  if (transitionType) params.transition_type = transitionType;
  const res = await API.get("/pass-analytics/expired/users", { params });
  return res.data;
}

export async function fetchExpiredTransitionDrilldown({ startDate, endDate, fromType, transition, toType }) {
  const params = { start_date: startDate, end_date: endDate, from_type: fromType, transition };
  if (toType) params.to_type = toType;
  const res = await API.get("/pass-analytics/expired/transition-drilldown", { params });
  return res.data;
}

// ── Pass Analytics: Purchased Passes ──

export async function fetchPurchasedSummary({ startDate, endDate }) {
  const res = await API.get("/pass-analytics/purchased/summary", {
    params: { start_date: startDate, end_date: endDate },
  });
  return res.data;
}

export async function fetchPurchasedUsers({ startDate, endDate, passType, lifecycle, limit = 200, offset = 0 }) {
  const params = { start_date: startDate, end_date: endDate, limit, offset };
  if (passType) params.pass_type = passType;
  if (lifecycle) params.lifecycle = lifecycle;
  const res = await API.get("/pass-analytics/purchased/users", { params });
  return res.data;
}

// ── Pass Analytics: Potential Purchases ──

export async function fetchPotentialPurchases({ expiredStartDate, expiredEndDate }) {
  const res = await API.get("/pass-analytics/potential", {
    params: { expired_start_date: expiredStartDate, expired_end_date: expiredEndDate },
  });
  return res.data;
}

// ══════════════════════════════════════════
//  OPS PLANNING
// ══════════════════════════════════════════

// ── Buses ──
export async function fetchBuses(filters = {}) {
  const res = await API.get("/ops-plan/buses", { params: filters });
  return res.data;
}

export async function fetchBusDashboard() {
  const res = await API.get("/ops-plan/buses/dashboard");
  return res.data;
}

export async function createBus(data) {
  const res = await API.post("/ops-plan/buses", data);
  return res.data;
}

export async function updateBus(id, data) {
  const res = await API.put(`/ops-plan/buses/${id}`, data);
  return res.data;
}

export async function deleteBus(id) {
  const res = await API.delete(`/ops-plan/buses/${id}`);
  return res.data;
}

export async function fetchBusHistory(id) {
  const res = await API.get(`/ops-plan/buses/${id}/history`);
  return res.data;
}

// ── Drivers ──
export async function fetchDrivers(filters = {}) {
  const params = {};
  if (filters.status) params.status = filters.status;
  const res = await API.get("/ops-plan/drivers", { params });
  return res.data;
}

export async function refreshActiveDrivers() {
  const res = await API.post("/ops-plan/drivers/refresh-active");
  return res.data;
}

export async function createDriver(data) {
  const res = await API.post("/ops-plan/drivers", data);
  return res.data;
}

export async function updateDriver(id, data) {
  const res = await API.put(`/ops-plan/drivers/${id}`, data);
  return res.data;
}

export async function deleteDriver(id) {
  const res = await API.delete(`/ops-plan/drivers/${id}`);
  return res.data;
}

// ── Attendance ──
export async function fetchAttendance(date) {
  const res = await API.get("/ops-plan/attendance", { params: { date } });
  return res.data;
}

export async function fetchAttendanceSummary(startDate, endDate) {
  const res = await API.get("/ops-plan/attendance/summary", {
    params: { start_date: startDate, end_date: endDate },
  });
  return res.data;
}

export async function saveAttendance(records) {
  const res = await API.post("/ops-plan/attendance", { records });
  return res.data;
}

export async function updateAttendance(id, data) {
  const res = await API.put(`/ops-plan/attendance/${id}`, data);
  return res.data;
}

// ── Rosters ──
export async function fetchRosters(filters = {}) {
  const params = {};
  if (filters.planDate) params.plan_date = filters.planDate;
  if (filters.dayCategory) params.day_category = filters.dayCategory;
  if (filters.planType) params.plan_type = filters.planType;
  if (filters.status) params.status = filters.status;
  if (filters.rosterType) params.roster_type = filters.rosterType;
  if (filters.route) params.route = filters.route;
  const res = await API.get("/ops-plan/rosters", { params });
  return res.data;
}

export async function fetchRoster(id) {
  const res = await API.get(`/ops-plan/rosters/${id}`);
  return res.data;
}

export async function fetchRosterSummary(filters = {}) {
  const params = {};
  if (filters.planDate) params.plan_date = filters.planDate;
  if (filters.dayCategory) params.day_category = filters.dayCategory;
  if (filters.status) params.status = filters.status;
  if (filters.rosterType) params.roster_type = filters.rosterType;
  const res = await API.get("/ops-plan/rosters/summary", { params });
  return res.data;
}

export async function createRoster(data) {
  const res = await API.post("/ops-plan/rosters", data);
  return res.data;
}

export async function updateRoster(id, data) {
  const res = await API.put(`/ops-plan/rosters/${id}`, data);
  return res.data;
}

export async function deleteRoster(id) {
  const res = await API.delete(`/ops-plan/rosters/${id}`);
  return res.data;
}

export async function activateRoster(id) {
  const res = await API.post(`/ops-plan/rosters/${id}/activate`);
  return res.data;
}

export async function archiveRoster(id) {
  const res = await API.post(`/ops-plan/rosters/${id}/archive`);
  return res.data;
}

export async function cloneRoster(id) {
  const res = await API.post(`/ops-plan/rosters/${id}/clone`);
  return res.data;
}

export async function fetchRosterMetrics(id) {
  const res = await API.get(`/ops-plan/rosters/${id}/metrics`);
  return res.data;
}

// ── Routes ──
export async function fetchRouteBreakdown(filters = {}) {
  const params = {};
  if (filters.rosterType) params.roster_type = filters.rosterType;
  if (filters.search) params.search = filters.search;
  const res = await API.get("/ops-plan/routes", { params });
  return res.data;
}

export async function fetchRouteRosters(routeName) {
  const res = await API.get(`/ops-plan/routes/${encodeURIComponent(routeName)}/rosters`);
  return res.data;
}

// ── Master Sheet ──
export async function fetchMasterSheet(targetDate) {
  const res = await API.get("/ops-plan/master-sheet", { params: { target_date: targetDate } });
  return res.data;
}

export async function generateMasterSheet(targetDate) {
  const res = await API.post("/ops-plan/master-sheet/generate", null, { params: { target_date: targetDate } });
  return res.data;
}

export async function updateAssignment(id, data) {
  const res = await API.put(`/ops-plan/master-sheet/${id}`, data);
  return res.data;
}

export async function fetchDayType(targetDate) {
  const res = await API.get("/ops-plan/day-type", { params: { target_date: targetDate } });
  return res.data;
}

// ── Trips ──
export async function addTrip(rosterId, data) {
  const res = await API.post(`/ops-plan/rosters/${rosterId}/trips`, data);
  return res.data;
}

export async function updateTrip(id, data) {
  const res = await API.put(`/ops-plan/trips/${id}`, data);
  return res.data;
}

export async function deleteTrip(id) {
  const res = await API.delete(`/ops-plan/trips/${id}`);
  return res.data;
}

// ── CSV Import/Export ──
export async function importOpsCsv(file) {
  const form = new FormData();
  form.append("file", file);
  const res = await API.post("/ops-plan/import/csv", form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return res.data;
}

export async function exportOpsCsv() {
  const res = await API.get("/ops-plan/export/csv", { responseType: "blob" });
  const url = window.URL.createObjectURL(res.data);
  const a = document.createElement("a");
  a.href = url;
  a.download = "ops_plan_export.csv";
  a.click();
  window.URL.revokeObjectURL(url);
}

// ══════════════════════════════════════════
//  HISTORICAL OPS PLAN
// ══════════════════════════════════════════

export async function importHistoricalXlsx(file, year = 2026) {
  const form = new FormData();
  form.append("file", file);
  const res = await API.post("/ops-plan/historical/import", form, {
    headers: { "Content-Type": "multipart/form-data" },
    params: { year },
    timeout: 600000,
  });
  return res.data;
}

export async function fetchHistoricalDates() {
  const res = await API.get("/ops-plan/historical/dates");
  return res.data;
}

export async function fetchHistoricalPlan(targetDate, rosterNumber) {
  const params = { target_date: targetDate };
  if (rosterNumber) params.roster_number = rosterNumber;
  const res = await API.get("/ops-plan/historical/plan", { params });
  return res.data;
}

export async function fetchRosterTracker(rosterNumber, startDate, endDate) {
  const params = { roster_number: rosterNumber };
  if (startDate) params.start_date = startDate;
  if (endDate) params.end_date = endDate;
  const res = await API.get("/ops-plan/historical/roster-tracker", { params });
  return res.data;
}

export async function fetchBusTracker(busNumber, startDate, endDate) {
  const params = { bus_number: busNumber };
  if (startDate) params.start_date = startDate;
  if (endDate) params.end_date = endDate;
  const res = await API.get("/ops-plan/historical/bus-tracker", { params });
  return res.data;
}

export async function fetchHistoricalSummary(startDate, endDate) {
  const params = {};
  if (startDate) params.start_date = startDate;
  if (endDate) params.end_date = endDate;
  const res = await API.get("/ops-plan/historical/summary", { params });
  return res.data;
}

// ══════════════════════════════════════════
//  FORECAST
// ══════════════════════════════════════════

export async function fetchMonthStartForecast(month = "2026-04") {
  const res = await API.get("/forecast/month-start", { params: { month } });
  return res.data;
}

export async function fetchDailyUpdateForecast(month = "2026-04") {
  const res = await API.get("/forecast/daily-update", { params: { month } });
  return res.data;
}

export async function fetchForecastScorecard(month = "2026-04", mode = "plan", lookbackWeeks = 4) {
  const res = await API.get("/forecast/scorecard", {
    params: { month, mode, lookback_weeks: lookbackWeeks },
    timeout: 120000,
  });
  return res.data;
}
