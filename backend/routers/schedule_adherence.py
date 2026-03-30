from fastapi import APIRouter, Query
from typing import Optional
from db import run_query
from queries.schedule_adherence import SCHEDULE_ADHERENCE_QUERY
from queries.slot_adherence import SLOT_ADHERENCE_QUERY, STOP_DETAIL_QUERY
from queries.booking_metrics import BOOKING_METRICS_QUERY, TRIP_BOOKING_METRICS_QUERY
from queries.survey import SURVEY_QUERY
import pandas as pd
import os

router = APIRouter(prefix="/api/schedule-adherence", tags=["Schedule Adherence"])

# Load route name lookup from CSV once
_csv_path = os.path.join(os.path.dirname(__file__), "..", "route_categories.csv")
_route_csv = pd.read_csv(_csv_path)[["ROUTE_ID", "ROUTE_NAME"]].dropna()
_route_name_map = dict(zip(_route_csv["ROUTE_ID"], _route_csv["ROUTE_NAME"]))


@router.get("")
def get_schedule_adherence(
    start_date: str = Query(..., description="Start date (YYYY-MM-DD)"),
    end_date: str = Query(..., description="End date (YYYY-MM-DD)"),
    route_ids: Optional[str] = Query(None, description="Comma-separated route IDs"),
    day_type: Optional[str] = Query(None, description="Weekend or Weekday"),
    day_of_week: Optional[str] = Query(None, description="Day name (Mon, Tue, etc.)"),
    time_of_day: Optional[str] = Query(None, description="Morning, Afternoon, or Evening"),
    hour: Optional[int] = Query(None, ge=0, le=23, description="Hour of day (0-23)"),
):
    df = run_query(SCHEDULE_ADHERENCE_QUERY, {
        "start_date": start_date,
        "end_date": end_date,
    }, query_tag="schedule-adherence")

    if df.empty:
        return {"data": [], "summary": {}, "booking_metrics": {}}

    # Normalize column names to lowercase
    df.columns = [c.lower() for c in df.columns]

    # Prefer route names from CSV over Snowflake (CSV names are curated)
    df["route_name"] = df.apply(
        lambda r: _route_name_map.get(r["route_id"],
            r["route_name"] if pd.notna(r["route_name"]) and str(r["route_name"]).strip() else r["route_id"]),
        axis=1,
    )

    # Apply client-side filters
    if route_ids:
        ids = [r.strip() for r in route_ids.split(",")]
        df = df[df["route_id"].isin(ids)]
    if day_type:
        df = df[df["day_type"] == day_type]
    if day_of_week:
        df = df[df["day_of_week"] == day_of_week]
    if time_of_day:
        df = df[df["time_of_day"] == time_of_day]
    if hour is not None:
        df = df[df["hour"] == hour]

    # Compute booking-weighted summary
    total_bookings = int(df["bookings"].sum()) if not df.empty else 0

    def wavg(col):
        if df.empty or total_bookings == 0:
            return 0
        valid = df[[col, "bookings"]].dropna()
        w = valid["bookings"]
        if w.sum() == 0:
            return 0
        return round(float((valid[col] * w).sum() / w.sum()), 4)

    avg_on_time = wavg("on_time_perc")
    avg_delayed = wavg("delayed_perc")
    avg_before_time = wavg("before_time_perc")
    avg_gps_missing = wavg("gps_missing_perc")

    # Convert date column to string for JSON
    df["date"] = df["date"].astype(str)

    # Run booking metrics (cancelled/rescheduled counts + SSK) per route
    route_metrics = {}
    filtered_ids = df["route_id"].unique().tolist() if not df.empty else []
    if filtered_ids:
        placeholders = ", ".join([f"'{rid}'" for rid in filtered_ids])
        metrics_sql = BOOKING_METRICS_QUERY.replace("{route_ids_placeholder}", placeholders)
        try:
            mdf = run_query(metrics_sql, {"start_date": start_date, "end_date": end_date}, query_tag="booking-metrics")
            if not mdf.empty:
                mdf.columns = [c.lower() for c in mdf.columns]
                for rid, grp in mdf.groupby("route_id"):
                    total_ssk = float(grp["ssk"].fillna(0).sum())
                    total_ask = float(grp["ask"].fillna(0).sum())
                    route_metrics[rid] = {
                        "system_cancelled": int(grp["system_cancelled"].sum()),
                        "system_rescheduled": int(grp["system_rescheduled"].sum()),
                        "user_cancelled": int(grp["user_cancelled"].sum()),
                        "user_rescheduled": int(grp["user_rescheduled"].sum()),
                        "ssk_pct": round(total_ssk / total_ask * 100, 1) if total_ask > 0 else 0,
                    }
        except Exception:
            pass  # booking metrics are supplementary, don't fail the main response

    # Add per-route NPS from survey data
    try:
        sdf = run_query(SURVEY_QUERY, {"start_date": start_date, "end_date": end_date}, query_tag="survey-nps-per-route")
        if not sdf.empty:
            sdf.columns = [c.lower() for c in sdf.columns]
            if filtered_ids:
                sdf = sdf[sdf["route_id"].isin(filtered_ids)]
            ratings = sdf[sdf["question_key"] == "rating"].copy()
            ratings["rating_num"] = pd.to_numeric(ratings["answer_value"], errors="coerce")
            ratings = ratings[ratings["rating_num"].between(1, 5)]
            for rid, grp in ratings.groupby("route_id"):
                total = len(grp)
                if total == 0:
                    continue
                promoters = int((grp["rating_num"] >= 4).sum())
                detractors = int((grp["rating_num"] <= 2).sum())
                nps = round((promoters - detractors) / total * 100, 1)
                avg_r = round(float(grp["rating_num"].mean()), 1)
                if rid not in route_metrics:
                    route_metrics[rid] = {}
                route_metrics[rid]["nps"] = nps
                route_metrics[rid]["avg_rating"] = avg_r
                route_metrics[rid]["total_ratings"] = total
    except Exception:
        pass

    return {
        "data": df.to_dict(orient="records"),
        "summary": {
            "total_bookings": total_bookings,
            "avg_on_time_perc": avg_on_time,
            "avg_delayed_perc": avg_delayed,
            "avg_before_time_perc": avg_before_time,
            "avg_gps_missing_perc": avg_gps_missing,
        },
        "booking_metrics": route_metrics,
    }


@router.get("/routes")
def get_routes():
    """Return distinct routes from the route categories CSV."""
    import os
    csv_path = os.path.join(os.path.dirname(__file__), "..", "route_categories.csv")
    df = pd.read_csv(csv_path)
    routes = df[["ROUTE_ID", "ROUTE_NAME", "ROUTE_NUMBER", "LENGTH_CATEGORY"]].dropna(subset=["ROUTE_ID"]).to_dict(orient="records")
    return {"routes": routes}


@router.get("/route/{route_id}/slots")
def get_slot_adherence(
    route_id: str,
    start_date: str = Query(...),
    end_date: str = Query(...),
):
    df = run_query(SLOT_ADHERENCE_QUERY, {
        "start_date": start_date,
        "end_date": end_date,
        "route_id": route_id,
    }, query_tag="slot-adherence")

    if df.empty:
        return {"data": [], "slots": [], "dates": []}

    df.columns = [c.lower() for c in df.columns]
    df["date"] = df["date"].astype(str)

    slots = sorted(df["slot"].unique().tolist())
    dates = sorted(df["date"].unique().tolist())

    # Merge per-trip booking metrics (cancelled/rescheduled + SSK)
    records = df.to_dict(orient="records")
    try:
        mdf = run_query(TRIP_BOOKING_METRICS_QUERY, {
            "start_date": start_date, "end_date": end_date, "route_id": route_id,
        }, query_tag="trip-booking-metrics")
        if not mdf.empty:
            mdf.columns = [c.lower() for c in mdf.columns]
            metrics_map = {}
            for _, row in mdf.iterrows():
                ssk = float(row["ssk"]) if pd.notna(row["ssk"]) else 0
                ask = float(row["ask"]) if pd.notna(row["ask"]) else 0
                metrics_map[row["trip_id"]] = {
                    "system_cancelled": int(row["system_cancelled"]),
                    "system_rescheduled": int(row["system_rescheduled"]),
                    "user_cancelled": int(row["user_cancelled"]),
                    "user_rescheduled": int(row["user_rescheduled"]),
                    "ssk": ssk,
                    "ask": ask,
                    "ssk_pct": round(ssk / ask * 100, 1) if ask > 0 else 0,
                }
            for rec in records:
                m = metrics_map.get(rec.get("trip_id"), {})
                rec["system_cancelled"] = m.get("system_cancelled", 0)
                rec["system_rescheduled"] = m.get("system_rescheduled", 0)
                rec["user_cancelled"] = m.get("user_cancelled", 0)
                rec["user_rescheduled"] = m.get("user_rescheduled", 0)
                rec["ssk"] = m.get("ssk", 0)
                rec["ask"] = m.get("ask", 0)
                rec["ssk_pct"] = m.get("ssk_pct", 0)
    except Exception:
        pass

    return {
        "data": records,
        "slots": slots,
        "dates": dates,
    }


@router.get("/trip/{trip_id}/stops")
def get_stop_detail(trip_id: str):
    df = run_query(STOP_DETAIL_QUERY, {"trip_id": trip_id}, query_tag="stop-detail")

    if df.empty:
        return {"data": []}

    df.columns = [c.lower() for c in df.columns]
    # Replace NaN/inf with None to avoid JSON serialization errors
    df = df.replace({float('nan'): None, float('inf'): None, float('-inf'): None})
    records = df.to_dict(orient="records")
    # Ensure no remaining float NaN sneak through
    for rec in records:
        for k, v in rec.items():
            if isinstance(v, float) and (v != v or v == float('inf') or v == float('-inf')):
                rec[k] = None
    return {"data": records}
