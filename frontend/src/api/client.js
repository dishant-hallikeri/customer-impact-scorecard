import axios from "axios";

const API = axios.create({ baseURL: import.meta.env.VITE_API_URL || "http://localhost:8001/api" });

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

export async function fetchSurvey({ startDate, endDate, routeIds, routeId, tripId }) {
  const params = { start_date: startDate, end_date: endDate };
  if (tripId) params.trip_id = tripId;
  else if (routeId) params.route_id = routeId;
  else if (routeIds && routeIds.length > 0) params.route_ids = routeIds.join(",");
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
