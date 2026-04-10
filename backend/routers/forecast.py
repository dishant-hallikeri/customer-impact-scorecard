import csv
import math
import os
import logging
from datetime import date, timedelta
from typing import Optional

import numpy as np
import pandas as pd
from fastapi import APIRouter, Query, HTTPException

from db import run_query
from queries.forecast import DAILY_ACTUALS_SIMPLE_QUERY
from services.forecast_engine import build_scorecard


def _sanitize(obj):
    """Convert numpy types and NaN/Inf to JSON-safe Python types."""
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        v = float(obj)
        return 0.0 if (math.isnan(v) or math.isinf(v)) else v
    if isinstance(obj, np.ndarray):
        return [_sanitize(v) for v in obj.tolist()]
    if isinstance(obj, float):
        return 0.0 if (math.isnan(obj) or math.isinf(obj)) else obj
    if isinstance(obj, dict):
        return {k: _sanitize(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_sanitize(v) for v in obj]
    return obj

router = APIRouter(prefix="/api/forecast", tags=["forecast"])
logger = logging.getLogger("forecast")

# ── Forecast CSV parsing ──

FORECAST_CSV = os.path.join(os.path.dirname(__file__), "..", "..", "Forecast Model April 2026 V1.csv")


def _parse_num(s: str) -> float:
    """Parse a number string like '164,330' or '47%' into a float."""
    if not s or not s.strip():
        return 0.0
    s = s.strip().replace(",", "").replace("₹", "").replace(" KM", "")
    if s.endswith("%"):
        return float(s[:-1]) / 100.0
    try:
        return float(s)
    except ValueError:
        return 0.0


def _load_april_plan() -> list[dict]:
    """Parse forecast CSV and return April daily planned metrics."""
    with open(FORECAST_CSV, "r") as f:
        reader = csv.reader(f)
        rows = list(reader)

    r0 = rows[0]  # month markers (3=March, 4=April)

    def find_april_cols(search_start: int) -> tuple[int, int]:
        first = last = None
        for i in range(search_start, min(search_start + 80, len(r0))):
            if r0[i] == "4":
                if first is None:
                    first = i
                last = i
            elif first is not None:
                break
        return (first, last + 1) if first and last else (None, None)

    # Section start points (where '3' begins in row 0)
    sections = {
        "trips": find_april_cols(28),
        "ssk_pct": find_april_cols(65),
        "buses": find_april_cols(102),
        "gtv": find_april_cols(174),
        "ask": find_april_cols(210),
        "bus_days": find_april_cols(246),
        "km": find_april_cols(282),
    }

    # Row 2 = Overall, Row 3 = Peak, Row 4 = Off-Peak
    overall = rows[2]
    peak = rows[3]
    offpeak = rows[4]

    april_days = []
    # April 2026 has 30 days
    for day_idx in range(30):
        d = date(2026, 4, 1) + timedelta(days=day_idx)
        entry = {"date": d.isoformat(), "day_of_week": d.strftime("%A")}

        for metric, (start, end) in sections.items():
            if start is None:
                continue
            col = start + day_idx
            if col < end:
                entry[f"plan_{metric}"] = _parse_num(overall[col])
                entry[f"plan_{metric}_peak"] = _parse_num(peak[col])
                entry[f"plan_{metric}_offpeak"] = _parse_num(offpeak[col])
            else:
                entry[f"plan_{metric}"] = 0.0

        # Derive fare_per_km from plan data
        ssk = entry.get("plan_gtv", 0)
        ask = entry.get("plan_ask", 0)
        km = entry.get("plan_km", 0)
        ssk_pct = entry.get("plan_ssk_pct", 0)

        # SSK (Seat Sold KM) = ASK * SSK%
        ssk_val = ask * ssk_pct if ask and ssk_pct else 0
        entry["plan_ssk"] = round(ssk_val, 0)

        # Fare per KM = GTV / SSK
        if ssk_val > 0:
            entry["plan_fare_per_km"] = round(ssk / ssk_val, 2)
        else:
            entry["plan_fare_per_km"] = 0.0

        april_days.append(entry)

    return april_days


# Cache the plan so we don't re-parse on every request
_plan_cache = None


def _get_plan():
    global _plan_cache
    if _plan_cache is None:
        _plan_cache = _load_april_plan()
    return _plan_cache


# ── Endpoints ──


@router.get("/month-start")
def month_start_forecast(
    month: str = Query("2026-04", description="Month in YYYY-MM format"),
):
    """Month-starting forecast: full month projection based on ops plan."""
    plan = _get_plan()

    # Aggregate summary
    total_gtv = sum(d["plan_gtv"] for d in plan)
    total_ask = sum(d["plan_ask"] for d in plan)
    total_km = sum(d["plan_km"] for d in plan)
    total_ssk = sum(d["plan_ssk"] for d in plan)
    avg_buses = sum(d["plan_buses"] for d in plan) / len(plan)
    avg_ssk_pct = total_ssk / total_ask if total_ask else 0
    avg_fare_per_km = total_gtv / total_ssk if total_ssk else 0

    summary = {
        "month": month,
        "total_days": len(plan),
        "total_revenue": round(total_gtv, 0),
        "avg_daily_revenue": round(total_gtv / len(plan), 0),
        "avg_ssk_pct": round(avg_ssk_pct * 100, 2),
        "avg_fare_per_km": round(avg_fare_per_km, 2),
        "avg_buses": round(avg_buses, 1),
        "total_km": round(total_km, 0),
        "total_trips": round(sum(d["plan_trips"] for d in plan), 0),
    }

    return {"summary": summary, "daily": plan}


@router.get("/daily-update")
def daily_update_forecast(
    month: str = Query("2026-04", description="Month in YYYY-MM format"),
):
    """
    Daily-updating forecast: blends actuals (past days) with plan (future days).
    Adjusts remaining forecast based on actual performance trends.
    """
    plan = _get_plan()
    today = date.today()

    start_date = date(2026, 4, 1)
    end_date = min(today - timedelta(days=1), date(2026, 4, 30))

    # Fetch actuals from Snowflake for days that have passed
    actuals_map = {}
    if end_date >= start_date:
        try:
            df = run_query(
                DAILY_ACTUALS_SIMPLE_QUERY,
                {"start_date": start_date.isoformat(), "end_date": end_date.isoformat()},
                query_tag="forecast-daily-actuals",
            )
            if not df.empty:
                df.columns = [c.lower() for c in df.columns]
                df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
                for _, row in df.iterrows():
                    actuals_map[row["date"]] = {
                        "actual_trips": int(row.get("total_trips", 0)),
                        "actual_buses": int(row.get("buses_deployed", 0)),
                        "actual_gtv": float(row.get("gtv", 0)),
                        "actual_passengers": int(row.get("total_passengers", 0)),
                    }
        except Exception as e:
            logger.warning("Could not fetch actuals from Snowflake: %s", e)

    # Compute adjustment factors from actuals vs plan
    actual_gtv_total = 0
    plan_gtv_for_actuals = 0
    actual_buses_total = 0
    plan_buses_for_actuals = 0
    actual_days = 0

    blended = []
    for day in plan:
        d = day.copy()
        date_str = d["date"]

        if date_str in actuals_map:
            # Use actuals
            act = actuals_map[date_str]
            d["source"] = "actual"
            d["actual_gtv"] = act["actual_gtv"]
            d["actual_buses"] = act["actual_buses"]
            d["actual_trips"] = act["actual_trips"]
            d["actual_passengers"] = act["actual_passengers"]

            # Compute actual SSK% and fare/km (approximation using plan ASK)
            plan_ask = d.get("plan_ask", 0)
            if plan_ask > 0 and act["actual_gtv"] > 0:
                # Estimate SSK from revenue ratio
                plan_gtv = d.get("plan_gtv", 1)
                plan_ssk = d.get("plan_ssk", 0)
                if plan_gtv > 0:
                    revenue_ratio = act["actual_gtv"] / plan_gtv
                    estimated_ssk = plan_ssk * revenue_ratio
                    d["actual_ssk_pct"] = round((estimated_ssk / plan_ask) * 100, 2)
                    d["actual_fare_per_km"] = round(act["actual_gtv"] / estimated_ssk, 2) if estimated_ssk > 0 else 0
                else:
                    d["actual_ssk_pct"] = 0
                    d["actual_fare_per_km"] = 0

            # Track for adjustment
            actual_gtv_total += act["actual_gtv"]
            plan_gtv_for_actuals += d.get("plan_gtv", 0)
            actual_buses_total += act["actual_buses"]
            plan_buses_for_actuals += d.get("plan_buses", 0)
            actual_days += 1
        else:
            d["source"] = "forecast"

        blended.append(d)

    # Compute adjustment factor for remaining forecast days
    gtv_adjustment = (actual_gtv_total / plan_gtv_for_actuals) if plan_gtv_for_actuals > 0 else 1.0
    buses_adjustment = (actual_buses_total / plan_buses_for_actuals) if plan_buses_for_actuals > 0 else 1.0

    # Apply adjustment to future days
    for d in blended:
        if d["source"] == "forecast":
            d["adjusted_gtv"] = round(d["plan_gtv"] * gtv_adjustment, 0)
            d["adjusted_buses"] = round(d["plan_buses"] * buses_adjustment, 1)
            # SSK% and fare/km stay at plan level (structural, not scaling)
            d["adjusted_ssk_pct"] = d["plan_ssk_pct"] * 100
            d["adjusted_fare_per_km"] = d["plan_fare_per_km"]

    # Summary: actuals + adjusted forecast
    total_actual_gtv = sum(d.get("actual_gtv", 0) for d in blended if d["source"] == "actual")
    total_forecast_gtv = sum(d.get("adjusted_gtv", d.get("plan_gtv", 0)) for d in blended if d["source"] == "forecast")
    total_plan_gtv = sum(d["plan_gtv"] for d in blended)

    remaining_days = len([d for d in blended if d["source"] == "forecast"])

    summary = {
        "month": month,
        "total_days": len(plan),
        "actual_days": actual_days,
        "remaining_days": remaining_days,
        "gtv_adjustment_factor": round(gtv_adjustment, 3),
        "buses_adjustment_factor": round(buses_adjustment, 3),
        # Month-start plan totals
        "plan_total_revenue": round(total_plan_gtv, 0),
        "plan_avg_ssk_pct": round(
            sum(d["plan_ssk_pct"] for d in plan) / len(plan) * 100, 2
        ),
        "plan_avg_fare_per_km": round(
            sum(d["plan_fare_per_km"] for d in plan) / len(plan), 2
        ),
        "plan_avg_buses": round(sum(d["plan_buses"] for d in plan) / len(plan), 1),
        # Updated projection
        "projected_total_revenue": round(total_actual_gtv + total_forecast_gtv, 0),
        "actual_revenue_so_far": round(total_actual_gtv, 0),
        "remaining_forecast_revenue": round(total_forecast_gtv, 0),
        "revenue_variance_pct": round(
            ((total_actual_gtv + total_forecast_gtv) / total_plan_gtv - 1) * 100, 2
        ) if total_plan_gtv > 0 else 0,
    }

    return {"summary": summary, "daily": blended}


# ── Roster-Driven Scorecard ──


@router.get("/scorecard")
def forecast_scorecard(
    month: str = Query("2026-04", description="Month in YYYY-MM format"),
    mode: str = Query("plan", description="'plan' (all projected) or 'live' (actuals + forecast)"),
    lookback_weeks: int = Query(4, description="Weeks of history to average"),
):
    """
    Roster-driven forecast scorecard.
    Resolves planned trips from PostgreSQL rosters, maps to historical Snowflake
    actuals, and projects SSK%, Fare/KM, Bus Count by category.
    """
    if mode not in ("plan", "live"):
        raise HTTPException(status_code=400, detail="mode must be 'plan' or 'live'")
    if lookback_weeks < 1 or lookback_weeks > 12:
        raise HTTPException(status_code=400, detail="lookback_weeks must be 1-12")

    try:
        result = build_scorecard(month=month, lookback_weeks=lookback_weeks, mode=mode)
        return _sanitize(result)
    except Exception as e:
        logger.exception("Scorecard build failed")
        raise HTTPException(status_code=500, detail=str(e))
