from fastapi import APIRouter, Query
from typing import Optional
from db import run_query
from queries.survey import SURVEY_QUERY

router = APIRouter(prefix="/api/survey", tags=["Survey"])


@router.get("")
def get_survey(
    start_date: str = Query(..., description="Start date (YYYY-MM-DD)"),
    end_date: str = Query(..., description="End date (YYYY-MM-DD)"),
    route_ids: Optional[str] = Query(None, description="Comma-separated route IDs"),
    route_id: Optional[str] = Query(None, description="Single route ID (for drill-down)"),
    trip_id: Optional[str] = Query(None, description="Single trip ID"),
    day_type: Optional[str] = Query(None, description="Weekend or Weekday"),
    day_of_week: Optional[str] = Query(None, description="Day name (Mon, Tue, etc.)"),
    time_of_day: Optional[str] = Query(None, description="Morning, Afternoon, or Evening"),
    hour: Optional[int] = Query(None, ge=0, le=23, description="Hour of day (0-23)"),
):
    df = run_query(SURVEY_QUERY, {
        "start_date": start_date,
        "end_date": end_date,
    }, query_tag="survey")

    if df.empty:
        return _empty_response()

    df.columns = [c.lower() for c in df.columns]

    # Filter by route/trip
    if trip_id:
        df = df[df["trip_id"] == trip_id]
    elif route_id:
        df = df[df["route_id"] == route_id]
    elif route_ids:
        ids = [r.strip() for r in route_ids.split(",")]
        df = df[df["route_id"].isin(ids)]

    # Apply time-based filters
    if day_type:
        df = df[df["day_type"] == day_type]
    if day_of_week:
        df = df[df["day_of_week"] == day_of_week]
    if time_of_day:
        df = df[df["time_of_day"] == time_of_day]
    if hour is not None:
        df = df[df["hour"] == hour]

    if df.empty:
        return _empty_response()

    # --- NPS / Ratings ---
    ratings_df = df[df["question_key"] == "rating"].copy()
    ratings_df["rating_num"] = ratings_df["answer_value"].apply(_try_int)
    ratings_df = ratings_df[ratings_df["rating_num"].notna()]

    total_ratings = len(ratings_df)
    distribution = {}
    if total_ratings > 0:
        for val in [5, 4, 3, 2, 1]:
            distribution[str(val)] = int((ratings_df["rating_num"] == val).sum())
        avg_rating = round(float(ratings_df["rating_num"].mean()), 2)
        promoters = int((ratings_df["rating_num"] >= 4).sum())
        detractors = int((ratings_df["rating_num"] <= 2).sum())
        nps = round((promoters - detractors) / total_ratings * 100, 1)
    else:
        avg_rating = 0
        nps = 0

    # --- Driver Rating ---
    driver_df = df[df["question_key"] == "driver_rating"].copy()
    driver_df["rating_num"] = driver_df["answer_value"].apply(_try_int)
    driver_df = driver_df[driver_df["rating_num"].notna()]
    avg_driver_rating = round(float(driver_df["rating_num"].mean()), 2) if len(driver_df) > 0 else None

    # --- Categories ---
    cat_df = df[df["question_key"] == "category"]
    category_counts = cat_df["answer_value"].value_counts().to_dict()

    # --- Sub-categories grouped by parent ---
    sub_map = {
        "sub_tracking": "Tracking and Ride Booking",
        "sub_route": "Route and Stops",
        "sub_timeliness": "Timeliness and Scheduling",
        "sub_comfort": "Comfort and Cleanliness",
        "sub_driver": "Driver Behaviour and Safety",
    }
    categories = []
    for key, parent_name in sub_map.items():
        sub_df = df[df["question_key"] == key]
        if sub_df.empty:
            continue
        sub_counts = sub_df["answer_value"].value_counts().to_dict()
        subcategories = [{"name": k, "count": int(v)} for k, v in sub_counts.items()]
        subcategories.sort(key=lambda x: x["count"], reverse=True)
        parent_count = category_counts.get(parent_name, 0)
        if parent_count == 0 and subcategories:
            parent_count = sum(s["count"] for s in subcategories)
        categories.append({
            "category": parent_name,
            "count": parent_count,
            "subcategories": subcategories,
        })
    # Add categories with no sub-details
    for cat_name, cat_count in category_counts.items():
        if cat_name not in [c["category"] for c in categories]:
            categories.append({"category": cat_name, "count": int(cat_count), "subcategories": []})
    categories.sort(key=lambda x: x["count"], reverse=True)

    # --- Testimonials (Tell us more) ---
    # Load route name map for enrichment
    import os as _os
    import pandas as _pd
    _csv = _os.path.join(_os.path.dirname(__file__), "..", "route_categories.csv")
    _rdf = _pd.read_csv(_csv)[["ROUTE_ID", "ROUTE_NAME"]].dropna()
    _rmap = dict(zip(_rdf["ROUTE_ID"], _rdf["ROUTE_NAME"]))

    tell_df = df[df["question_key"] == "tell_us_more"]
    testimonials = []
    for _, row in tell_df.iterrows():
        text = str(row["answer_value"]).strip()
        if text and len(text) > 2:
            # Find the rating for this booking
            booking_ratings = ratings_df[ratings_df["booking_id"] == row["booking_id"]]
            rating = int(booking_ratings["rating_num"].iloc[0]) if len(booking_ratings) > 0 else None
            trip_date = str(row.get("trip_date", "")) if _pd.notna(row.get("trip_date")) else None
            testimonials.append({
                "text": text,
                "route_id": row["route_id"],
                "route_name": _rmap.get(row["route_id"], row["route_id"]),
                "trip_id": row["trip_id"],
                "booking_id": row["booking_id"],
                "user_id": row.get("user_id", None),
                "rating": rating,
                "trip_date": trip_date,
                "trip_slot": row.get("trip_slot", None),
                "driver_name": row.get("driver_name", None),
                "vehicle_no": row.get("vehicle_no", None),
                "from_stop": row.get("from_stop_name", None),
                "to_stop": row.get("to_stop_name", None),
            })

    return {
        "nps": {
            "avg_rating": avg_rating,
            "nps_score": nps,
            "total_ratings": total_ratings,
            "distribution": distribution,
            "avg_driver_rating": avg_driver_rating,
        },
        "categories": categories,
        "testimonials": testimonials,
    }


def _try_int(val):
    try:
        v = int(float(val))
        return v if 1 <= v <= 5 else None
    except (ValueError, TypeError):
        return None


def _empty_response():
    return {
        "nps": {
            "avg_rating": 0,
            "nps_score": 0,
            "total_ratings": 0,
            "distribution": {"5": 0, "4": 0, "3": 0, "2": 0, "1": 0},
            "avg_driver_rating": None,
        },
        "categories": [],
        "testimonials": [],
    }
