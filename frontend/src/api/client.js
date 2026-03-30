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
