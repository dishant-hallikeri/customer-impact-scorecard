from fastapi import APIRouter, Query
from typing import Optional
from db import run_query
from queries.buswise_metrics import BUSWISE_DAILY_METRICS_QUERY
import pandas as pd

router = APIRouter(prefix="/api/buswise-metrics", tags=["Buswise Metrics"])


@router.get("")
def get_buswise_daily_metrics(
    start_date: str = Query(..., description="Start date (YYYY-MM-DD)"),
    end_date: str = Query(..., description="End date (YYYY-MM-DD)"),
    route_ids: Optional[str] = Query(None, description="Comma-separated route IDs"),
):
    df = run_query(
        BUSWISE_DAILY_METRICS_QUERY,
        {"start_date": start_date, "end_date": end_date},
        query_tag="buswise-daily-metrics",
    )

    if df.empty:
        return {"summary": {}, "by_date": [], "by_bus": []}

    df.columns = [c.lower() for c in df.columns]

    if route_ids:
        ids = [r.strip() for r in route_ids.split(",") if r.strip()]
        if ids:
            df = df[df["route_id"].isin(ids)]

    if df.empty:
        return {"summary": {}, "by_date": [], "by_bus": []}

    df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")

    summary = {
        "total_buses": int(df["bus_number"].nunique()),
        "total_trips": int(df["total_trips"].sum()),
        "total_bookings": int(df["total_bookings"].sum()),
        "avg_bookings_per_trip": round(
            df["total_bookings"].sum() / max(df["total_trips"].sum(), 1), 1
        ),
    }

    by_date = (
        df.groupby("date")
        .agg(
            buses=("bus_number", "nunique"),
            total_trips=("total_trips", "sum"),
            total_bookings=("total_bookings", "sum"),
        )
        .reset_index()
    )
    by_date["avg_bookings_per_trip"] = (
        by_date["total_bookings"] / by_date["total_trips"].clip(lower=1)
    ).round(1)
    by_date = by_date.sort_values("date").to_dict(orient="records")

    by_bus = (
        df.groupby(["bus_number", "route_id", "route_name"])
        .agg(
            days_active=("date", "nunique"),
            total_trips=("total_trips", "sum"),
            total_bookings=("total_bookings", "sum"),
        )
        .reset_index()
    )
    by_bus["avg_bookings_per_trip"] = (
        by_bus["total_bookings"] / by_bus["total_trips"].clip(lower=1)
    ).round(1)
    by_bus = by_bus.sort_values("total_bookings", ascending=False).to_dict(orient="records")

    return {"summary": summary, "by_date": by_date, "by_bus": by_bus}
