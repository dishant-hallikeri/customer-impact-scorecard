from fastapi import APIRouter, Query
from typing import Optional
from db import run_query
from queries.trip_cancellation import CANCELLED_TRIPS_QUERY, TOTAL_TRIPS_QUERY
import pandas as pd
import os

router = APIRouter(prefix="/api/trip-cancellation", tags=["Trip Cancellation"])


@router.get("")
def get_trip_cancellations(
    start_date: str = Query(..., description="Start date (YYYY-MM-DD)"),
    end_date: str = Query(..., description="End date (YYYY-MM-DD)"),
    route_ids: Optional[str] = Query(None, description="Comma-separated route IDs"),
):
    # Step 1: Get cancelled trips
    cancelled_df = run_query(CANCELLED_TRIPS_QUERY, {
        "start_date": start_date,
        "end_date": end_date,
    }, query_tag="cancelled-trips")

    if cancelled_df.empty:
        return {"data": [], "summary": {}, "by_route": [], "by_date": []}

    cancelled_df.columns = [c.lower() for c in cancelled_df.columns]

    # Join route names from CSV
    csv_path = os.path.join(os.path.dirname(__file__), "..", "route_categories.csv")
    routes_csv = pd.read_csv(csv_path)[["ROUTE_ID", "ROUTE_NAME", "ROUTE_NUMBER", "LENGTH_CATEGORY"]]
    routes_csv.columns = [c.lower() for c in routes_csv.columns]
    cancelled_df = cancelled_df.merge(routes_csv, on="route_id", how="left")

    # Filter by selected routes
    if route_ids:
        ids = [r.strip() for r in route_ids.split(",")]
        cancelled_df = cancelled_df[cancelled_df["route_id"].isin(ids)]

    if cancelled_df.empty:
        return {"data": [], "summary": {}, "by_route": [], "by_date": []}

    cancelled_df["date"] = cancelled_df["date"].astype(str)

    # Step 2: Get total trips only for routes that have cancellations
    cancelled_route_ids = cancelled_df["route_id"].unique().tolist()
    placeholders = ", ".join([f"'{rid}'" for rid in cancelled_route_ids])
    total_trips_sql = TOTAL_TRIPS_QUERY.replace("{route_ids_placeholder}", placeholders)
    totals_df = run_query(total_trips_sql, {
        "start_date": start_date,
        "end_date": end_date,
    }, query_tag="total-trips")
    totals_df.columns = [c.lower() for c in totals_df.columns]
    totals_map = dict(zip(totals_df["route_id"], totals_df["total_trips"]))

    # Step 3: Compute summary
    total_cancelled = int(cancelled_df["trip_id"].nunique())
    total_impacted_bookings = int(cancelled_df["impacted_bookings"].sum())
    total_scheduled = int(totals_df["total_trips"].sum())
    cancellation_rate = round(total_cancelled / total_scheduled * 100, 2) if total_scheduled > 0 else 0

    # Step 4: By route with trip details
    by_route = []
    for (route_id, route_name, route_number), group in cancelled_df.groupby(
        ["route_id", "route_name", "route_number"], dropna=False
    ):
        route_total = totals_map.get(route_id, 0)
        route_cancelled = int(group["trip_id"].nunique())
        cancel_rate = round(route_cancelled / route_total * 100, 1) if route_total > 0 else 0
        trips = group[["date", "trip_id", "scheduled_time", "cancellation_reason", "vehicle_no", "impacted_bookings"]].to_dict(orient="records")
        by_route.append({
            "route_id": route_id,
            "route_name": route_name,
            "route_number": route_number,
            "total_trips": route_total,
            "cancelled_trips": route_cancelled,
            "cancel_rate": cancel_rate,
            "impacted_bookings": int(group["impacted_bookings"].sum()),
            "trips": trips,
        })
    by_route.sort(key=lambda x: x["impacted_bookings"], reverse=True)

    # Step 5: By date
    by_date = (
        cancelled_df.groupby("date")
        .agg(
            cancelled=("trip_id", "nunique"),
            impacted_bookings=("impacted_bookings", "sum"),
        )
        .reset_index()
        .sort_values("date")
        .to_dict(orient="records")
    )

    return {
        "summary": {
            "total_scheduled": total_scheduled,
            "total_cancelled": total_cancelled,
            "cancellation_rate": cancellation_rate,
            "total_impacted_bookings": total_impacted_bookings,
        },
        "by_route": by_route,
        "by_date": by_date,
    }
