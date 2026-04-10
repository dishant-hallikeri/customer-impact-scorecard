"""
Roster-driven forecast engine.
Resolves planned trips per day from PostgreSQL rosters, fetches historical
averages from Snowflake, and projects scorecard metrics.
"""

import logging
import math
import time
from collections import defaultdict
from datetime import date, timedelta
from calendar import monthrange

import pandas as pd

from db import run_query
from ops_db import run_ops_query
from utils.route_mapper import map_route_name, get_route_info, get_unmapped_routes, clear_unmapped
from utils.scorecard_categories import classify_trip, ALL_CATEGORIES
from queries.forecast_historical import HISTORICAL_ROUTE_DAILY_QUERY

logger = logging.getLogger("forecast-engine")

# ── Holidays (treated as Sunday for forecast matching) ──
HOLIDAYS_2026 = {
    date(2026, 1, 26),   # Republic Day
    date(2026, 3, 10),   # Maha Shivaratri
    date(2026, 3, 30),   # Holi
    date(2026, 4, 2),    # Ram Navami
    date(2026, 4, 14),   # Ambedkar Jayanti
    date(2026, 5, 1),    # Maharashtra Day
    date(2026, 8, 15),   # Independence Day
    date(2026, 8, 18),   # Janmashtami
    date(2026, 10, 2),   # Gandhi Jayanti
    date(2026, 10, 20),  # Dussehra
    date(2026, 11, 10),  # Diwali
    date(2026, 11, 11),  # Diwali (day 2)
    date(2026, 12, 25),  # Christmas
}


def _safe_float(v) -> float:
    """Convert value to float, treating None/NaN as 0."""
    if v is None:
        return 0.0
    try:
        f = float(v)
        return 0.0 if math.isnan(f) or math.isinf(f) else f
    except (ValueError, TypeError):
        return 0.0


def _safe_round(v, digits=2) -> float:
    """Round, returning 0 for NaN/Inf."""
    if v is None or (isinstance(v, float) and (math.isnan(v) or math.isinf(v))):
        return 0.0
    return round(v, digits)


# ── Cache ──
_historical_cache: dict = {}
_cache_ts: float = 0
CACHE_TTL = 3600  # 1 hour


def _resolve_day_type(d: date) -> str:
    """Resolve date to ops day type for roster selection (ignores holidays)."""
    dow = d.weekday()
    if dow == 6:
        return "sunday"
    if dow == 5:
        week_num = (d.day - 1) // 7 + 1
        return "saturday_135" if week_num in (1, 3, 5) else "saturday_24"
    return "weekday"


def _parse_start_hour(time_str) -> int | None:
    """Parse 'HH:MM' text to hour integer."""
    if not time_str:
        return None
    try:
        return int(str(time_str).strip().split(":")[0])
    except (ValueError, IndexError):
        return None


def _prefetch_all_rosters_and_trips(month_start: date, month_end: date) -> tuple[dict, dict]:
    """
    Pre-fetch ALL active rosters and their trips.
    Returns two dicts (trips, buffer) keyed by:
      - date string (e.g. "2026-04-01") for date-specific rosters
      - day_type (e.g. "weekday") as fallback for rosters without plan_date
    """
    start_str = month_start.isoformat()
    end_str = month_end.isoformat()

    # Fetch all active rosters valid during this month
    # Include both date-specific rosters (plan_date in range) and
    # generic rosters (effective_from/until range, no plan_date or plan_date outside range)
    roster_sql = """
        SELECT r.id AS roster_id, r.bus_id, r.roster_number, r.plan_date,
               r.runs_sat_135, r.runs_sat_24, r.runs_sunday
        FROM rosters r
        WHERE r.status = 'active'
          AND (
            (r.plan_date >= %s AND r.plan_date <= %s)
            OR (r.plan_date IS NULL
                AND (r.effective_from IS NULL OR r.effective_from <= %s)
                AND (r.effective_until IS NULL OR r.effective_until >= %s))
          )
    """
    rosters_df = run_ops_query(roster_sql, (start_str, end_str, end_str, start_str))

    empty_result = {}
    if rosters_df.empty:
        return empty_result, empty_result

    roster_ids = rosters_df["roster_id"].tolist()

    # Fetch all trips for these rosters in one query
    placeholders = ",".join(["%s"] * len(roster_ids))
    trips_sql = f"""
        SELECT t.roster_id, t.trip_number, t.route_name, t.plan_type, t.km_running, t.total_km, t.start_time
        FROM trips t
        WHERE t.roster_id IN ({placeholders})
        ORDER BY t.roster_id, COALESCE(t.sequence, t.trip_number::int)
    """
    trips_df = run_ops_query(trips_sql, tuple(int(rid) for rid in roster_ids))

    # Build roster metadata lookup
    bus_map = {}
    roster_number_map = {}
    roster_plan_date = {}  # roster_id -> plan_date string or None
    roster_flags = {}
    for _, row in rosters_df.iterrows():
        rid = int(row["roster_id"])
        bus_map[rid] = row.get("bus_id")
        roster_number_map[rid] = row.get("roster_number")
        pd_val = row.get("plan_date")
        if pd_val is not None:
            roster_plan_date[rid] = str(pd_val)[:10]  # "2026-04-01"
        else:
            roster_plan_date[rid] = None
        roster_flags[rid] = {
            "runs_sat_135": bool(row.get("runs_sat_135")),
            "runs_sat_24": bool(row.get("runs_sat_24")),
            "runs_sunday": bool(row.get("runs_sunday")),
        }

    # Detect buffer-only rosters (all trips are "Buffer" route)
    buffer_roster_ids = set()
    trips_by_roster = defaultdict(list)
    if not trips_df.empty:
        roster_routes = defaultdict(set)
        for _, trip in trips_df.iterrows():
            rid = int(trip["roster_id"])
            rn = (trip.get("route_name") or "").strip().lower()
            pt = (trip.get("plan_type") or "").strip().lower()
            roster_routes[rid].add((rn, pt))
        for rid, route_plans in roster_routes.items():
            # Buffer if all trips are route "buffer" or plan_type "buffer"
            if all(rn == "buffer" or pt == "buffer" for rn, pt in route_plans):
                buffer_roster_ids.add(rid)

    # Build trip list per roster
    if not trips_df.empty:
        for _, trip in trips_df.iterrows():
            rid = int(trip["roster_id"])
            is_buffer = rid in buffer_roster_ids
            trip_plan_type = (trip.get("plan_type") or "").strip()
            trips_by_roster[rid].append({
                "roster_id": rid,
                "trip_number": trip["trip_number"],
                "route_name": trip["route_name"],
                "plan_type": trip_plan_type or None,
                "km_running": _safe_float(trip["km_running"]),
                "total_km": _safe_float(trip["total_km"]),
                "bus_id": bus_map.get(rid),
                "roster_number": roster_number_map.get(rid),
                "start_time": trip.get("start_time"),
                "start_hour": _parse_start_hour(trip.get("start_time")),
                "is_buffer": is_buffer,
            })

    # Classify: date-specific rosters go under their date key,
    # generic rosters go under day_type keys
    result = defaultdict(list)  # key: date_str or day_type
    buffer = defaultdict(list)

    for rid, trips in trips_by_roster.items():
        target = buffer if rid in buffer_roster_ids else result
        pd_str = roster_plan_date.get(rid)

        if pd_str:
            # Date-specific roster
            target[pd_str].extend(trips)
        else:
            # Generic roster — classify by day type
            flags = roster_flags.get(rid, {})
            target["weekday"].extend(trips)
            if flags.get("runs_sat_135"):
                target["saturday_135"].extend(trips)
            if flags.get("runs_sat_24"):
                target["saturday_24"].extend(trips)
            if flags.get("runs_sunday"):
                target["sunday"].extend(trips)

    logger.info("Pre-fetched %d rosters (%d buffer), %d trips. Date-specific dates: %d",
                len(rosters_df), len(buffer_roster_ids),
                len(trips_df) if not trips_df.empty else 0,
                len([k for k in result if k.startswith("20")]))
    return dict(result), dict(buffer)


def _fetch_historical_averages(lookback_start: str, lookback_end: str) -> dict:
    """
    Fetch historical route-level actuals from Snowflake.
    Returns dict with two keys:
      "slot":  keyed by (route_id, dow, slot_hour) — per-trip averages
      "daily": keyed by (route_id, dow)            — daily fallback averages
    """
    global _historical_cache, _cache_ts

    cache_key = f"{lookback_start}_{lookback_end}"
    if cache_key in _historical_cache and (time.time() - _cache_ts) < CACHE_TTL:
        return _historical_cache[cache_key]

    logger.info("Fetching historical data: %s to %s", lookback_start, lookback_end)
    df = run_query(
        HISTORICAL_ROUTE_DAILY_QUERY,
        {"lookback_start": lookback_start, "lookback_end": lookback_end},
        query_tag="forecast-scorecard-historical",
    )

    if df.empty:
        logger.warning("No historical data returned")
        return {"slot": {}, "daily": {}}

    df.columns = [c.lower() for c in df.columns]
    df["trip_date"] = pd.to_datetime(df["trip_date"])
    df["dow"] = df["trip_date"].dt.dayofweek  # 0=Mon ... 6=Sun

    # Remap holidays to Sunday (dow=6) so historical holiday data matches Sunday forecasts
    for idx, row in df.iterrows():
        d = row["trip_date"].date()
        if d in HOLIDAYS_2026:
            df.at[idx, "dow"] = 6

    # Slot-level averages: (route_id, dow, slot_hour)
    slot_averages = {}
    slot_grouped = df.groupby(["route_id", "dow", "slot_hour"])
    for (route_id, dow, slot_hour), group in slot_grouped:
        total_trips = group["trips"].sum()
        if total_trips == 0:
            continue
        slot_averages[(route_id, int(dow), int(slot_hour))] = {
            "avg_revenue_per_trip": group["total_revenue"].sum() / total_trips,
            "avg_ssk_per_trip": group["total_ssk"].sum() / total_trips,
            "avg_ask_per_trip": group["ask_total"].sum() / total_trips,
            "avg_ridership_per_trip": group["total_ridership"].sum() / total_trips,
            "total_trips": total_trips,
            "days": len(group),
        }

    # Daily-level averages: (route_id, dow) — aggregated across all slots
    daily_averages = {}
    daily_grouped = df.groupby(["route_id", "dow"])
    for (route_id, dow), group in daily_grouped:
        total_trips = group["trips"].sum()
        if total_trips == 0:
            continue
        daily_averages[(route_id, int(dow))] = {
            "avg_revenue_per_trip": group["total_revenue"].sum() / total_trips,
            "avg_ssk_per_trip": group["total_ssk"].sum() / total_trips,
            "avg_ask_per_trip": group["ask_total"].sum() / total_trips,
            "avg_ridership_per_trip": group["total_ridership"].sum() / total_trips,
            "total_trips": total_trips,
            "days": len(group),
        }

    result = {"slot": slot_averages, "daily": daily_averages}
    _historical_cache[cache_key] = result
    _cache_ts = time.time()
    logger.info("Historical averages: %d slot combos, %d daily combos",
                len(slot_averages), len(daily_averages))
    return result


def _average_hist_dicts(dicts: list[dict]) -> dict | None:
    """Weighted average of multiple hist metric dicts, weighted by total_trips."""
    if not dicts:
        return None
    total_weight = sum(d.get("total_trips", 1) for d in dicts)
    if total_weight == 0:
        total_weight = len(dicts)
    result = {}
    for key in ("avg_revenue_per_trip", "avg_ssk_per_trip", "avg_ask_per_trip", "avg_ridership_per_trip"):
        result[key] = sum(d.get(key, 0) * d.get("total_trips", 1) for d in dicts) / total_weight
    result["total_trips"] = total_weight
    result["days"] = sum(d.get("days", 0) for d in dicts)
    return result


def _find_slot_match(
    slot_averages: dict,
    daily_averages: dict,
    route_id: str | None,
    dow: int,
    start_hour: int | None,
    length_category: str,
) -> dict | None:
    """
    Three-tier fallback for trip matching:
      Tier 1: (route_id, dow, hour ± 1) — slot-level
      Tier 2: (route_id, dow)           — daily average
      Tier 3: (length_category, dow)    — category-level fallback
    """
    # Tier 1: slot-level match (±1 hour)
    if route_id and start_hour is not None:
        candidates = []
        for h in (start_hour, start_hour - 1, start_hour + 1):
            key = (route_id, dow, h)
            if key in slot_averages:
                candidates.append(slot_averages[key])
        if candidates:
            return _average_hist_dicts(candidates)

    # Tier 2: daily average for route + dow
    if route_id:
        daily_key = (route_id, dow)
        if daily_key in daily_averages:
            return daily_averages[daily_key]

    # Tier 3: category fallback
    return _category_fallback(daily_averages, length_category, dow)


def _category_fallback(daily_averages: dict, length_category: str, dow: int) -> dict | None:
    """Weighted average of all routes with same length_category + dow, weighted by total_trips."""
    candidates = []
    for (route_id, d), avg in daily_averages.items():
        if d != dow:
            continue
        info = get_route_info(route_id)
        if not info:
            continue
        if info.get("length_category", "").lower() == length_category.lower():
            candidates.append(avg)

    if not candidates:
        return None

    return _average_hist_dicts(candidates)


def build_scorecard(month: str, lookback_weeks: int = 4, mode: str = "plan") -> dict:
    """
    Build the BEST Chalo Bus Scorecard.

    Args:
        month: "YYYY-MM" format
        lookback_weeks: weeks of history to average
        mode: "plan" (all projected) or "live" (past=actuals, future=forecast)
    """
    clear_unmapped()

    year, mon = int(month[:4]), int(month[5:7])
    _, days_in_month = monthrange(year, mon)
    today = date.today()

    # Lookback window
    lookback_end = (today - timedelta(days=1)).isoformat()
    lookback_start = (today - timedelta(weeks=lookback_weeks)).isoformat()

    # Fetch historical averages (slot + daily)
    hist_data = _fetch_historical_averages(lookback_start, lookback_end)

    # For live mode, also fetch actuals for elapsed days of the target month
    actuals_by_date = {}       # date_str -> {totals + routes}
    actuals_by_slot = {}       # date_str -> {(route_id, slot_hour) -> row}
    if mode == "live":
        month_start = date(year, mon, 1)
        actual_end = min(today - timedelta(days=1), date(year, mon, days_in_month))
        if actual_end >= month_start:
            try:
                actual_df = run_query(
                    HISTORICAL_ROUTE_DAILY_QUERY,
                    {"lookback_start": month_start.isoformat(), "lookback_end": actual_end.isoformat()},
                    query_tag="forecast-scorecard-actuals",
                )
                if not actual_df.empty:
                    actual_df.columns = [c.lower() for c in actual_df.columns]
                    actual_df["trip_date"] = pd.to_datetime(actual_df["trip_date"]).dt.strftime("%Y-%m-%d")
                    for trip_date, group in actual_df.groupby("trip_date"):
                        actuals_by_date[trip_date] = {
                            "ask_total": group["ask_total"].sum(),
                            "total_ssk": group["total_ssk"].sum(),
                            "total_ridership": group["total_ridership"].sum(),
                            "total_revenue": group["total_revenue"].sum(),
                            "trips": group["trips"].sum(),
                            "routes": group.to_dict("records"),
                        }
                        # Build slot-level lookup for matching to planned trips
                        slot_map = {}
                        for _, row in group.iterrows():
                            rid = row.get("route_id")
                            sh = int(row.get("slot_hour", -1))
                            if rid and sh >= 0:
                                key = (rid, sh)
                                if key not in slot_map:
                                    slot_map[key] = defaultdict(float)
                                slot_map[key]["ask_total"] += _safe_float(row.get("ask_total", 0))
                                slot_map[key]["total_ssk"] += _safe_float(row.get("total_ssk", 0))
                                slot_map[key]["total_revenue"] += _safe_float(row.get("total_revenue", 0))
                                slot_map[key]["total_ridership"] += _safe_float(row.get("total_ridership", 0))
                                slot_map[key]["trips"] += _safe_float(row.get("trips", 0))
                        actuals_by_slot[trip_date] = dict(slot_map)
            except Exception as e:
                logger.warning("Could not fetch actuals: %s", e)

    # Pre-fetch all rosters and trips (2 queries total instead of 30*2)
    month_start_date = date(year, mon, 1)
    month_end_date = date(year, mon, days_in_month)
    trips_lookup, buffer_lookup = _prefetch_all_rosters_and_trips(month_start_date, month_end_date)

    def _get_trips_for_date(lookup: dict, d: date, day_type: str) -> list:
        """Get trips for a specific date: prefer date-specific, fall back to day_type."""
        date_key = d.isoformat()
        if date_key in lookup:
            return lookup[date_key]
        return lookup.get(day_type, [])

    # Build daily forecast
    daily = []
    category_totals = {cat: defaultdict(float) for cat in ALL_CATEGORIES}
    overall_totals = defaultdict(float)
    actual_day_count = 0

    for day_idx in range(days_in_month):
        d = date(year, mon, 1) + timedelta(days=day_idx)
        date_str = d.isoformat()
        day_type = _resolve_day_type(d)
        dow = 6 if d in HOLIDAYS_2026 else d.weekday()  # holidays match as Sunday
        is_weekend = day_type in ("saturday_135", "saturday_24", "sunday")

        day_entry = {
            "date": date_str,
            "day_type": day_type,
            "day_of_week": d.strftime("%A"),
        }

        # Check if we have actuals for this day (live mode)
        use_actual = mode == "live" and date_str in actuals_by_date
        if use_actual:
            actual_day_count += 1
            act = actuals_by_date[date_str]
            day_entry["source"] = "actual"
            day_entry["ask_total"] = act["ask_total"]
            day_entry["total_ssk"] = act["total_ssk"]
            day_entry["total_ridership"] = act["total_ridership"]
            day_entry["total_revenue"] = act["total_revenue"]
            day_entry["revenue_ex_gst"] = act["total_revenue"] / 1.05
            day_entry["trips"] = act["trips"]
            day_entry["ssk_pct"] = act["total_ssk"] / act["ask_total"] if act["ask_total"] > 0 else 0
            day_entry["fare_per_km_ex_gst"] = (act["total_revenue"] / 1.05) / act["total_ssk"] if act["total_ssk"] > 0 else 0

            # Assign actuals to categories by route
            day_cat_totals = {cat: defaultdict(float) for cat in ALL_CATEGORIES}
            for row in act["routes"]:
                route_id = row["route_id"]
                info = get_route_info(route_id)
                length_cat = info["length_category"] if info else "Short"
                cat = classify_trip(length_cat, True, day_type)
                day_cat_totals[cat]["ask_total"] += row.get("ask_total", 0) or 0
                day_cat_totals[cat]["total_ssk"] += row.get("total_ssk", 0) or 0
                day_cat_totals[cat]["total_revenue"] += row.get("total_revenue", 0) or 0
                day_cat_totals[cat]["total_ridership"] += row.get("total_ridership", 0) or 0
                day_cat_totals[cat]["trips"] += row.get("trips", 0) or 0

            day_entry["categories"] = {}
            for cat in ALL_CATEGORIES:
                ct = day_cat_totals[cat]
                rev = ct["total_revenue"]
                rev_ex = rev / 1.05
                ssk = ct["total_ssk"]
                ask = ct["ask_total"]
                day_entry["categories"][cat] = {
                    "ask_total": ask,
                    "total_ssk": ssk,
                    "ssk_pct": ssk / ask if ask > 0 else 0,
                    "total_revenue": rev,
                    "revenue_ex_gst": rev_ex,
                    "fare_per_km_ex_gst": rev_ex / ssk if ssk > 0 else 0,
                    "trips": ct["trips"],
                    "total_ridership": ct["total_ridership"],
                }
                for k, v in ct.items():
                    category_totals[cat][k] += v

            # Overall totals (use actuals)
            overall_totals["ask_total"] += act["ask_total"]
            overall_totals["total_ssk"] += act["total_ssk"]
            overall_totals["total_revenue"] += act["total_revenue"]
            overall_totals["total_ridership"] += act["total_ridership"]
            overall_totals["trips"] += act["trips"]

            # ── Build roster plan vs actual for this day ──
            slot_map = actuals_by_slot.get(date_str, {})
            planned_trips = _get_trips_for_date(trips_lookup, d, day_type)
            roster_detail = {}
            for trip in planned_trips:
                route_name = trip["route_name"]
                trip_plan_type = (trip.get("plan_type") or "Ops").strip()
                is_ops = trip_plan_type == "Ops"
                info = map_route_name(route_name) if route_name else None
                route_id = info["route_id"] if info else None
                start_hour = trip.get("start_hour")

                # Forecast (planned) for this trip — only ops trips get historical match
                if is_ops:
                    length_cat = info["length_category"] if info else "Short"
                    hist = _find_slot_match(
                        slot_averages=hist_data["slot"],
                        daily_averages=hist_data["daily"],
                        route_id=route_id, dow=dow,
                        start_hour=start_hour, length_category=length_cat,
                    )
                    plan_rev = _safe_float(hist["avg_revenue_per_trip"]) if hist else 0
                    plan_ssk = _safe_float(hist["avg_ssk_per_trip"]) if hist else 0
                    plan_ask = _safe_float(hist["avg_ask_per_trip"]) if hist else 0
                    plan_rider = _safe_float(hist["avg_ridership_per_trip"]) if hist else 0
                else:
                    plan_rev = plan_ssk = plan_ask = plan_rider = 0

                # Actual for this trip — match by route_id + start_hour ± 1
                # Divide slot totals by trip count to get per-trip actuals
                actual_trip = None
                if route_id and start_hour is not None:
                    for h in (start_hour, start_hour - 1, start_hour + 1):
                        if (route_id, h) in slot_map:
                            raw = slot_map[(route_id, h)]
                            n_trips = max(raw.get("trips", 1), 1)
                            actual_trip = {
                                k: v / n_trips for k, v in raw.items()
                            }
                            break

                rid = trip["roster_id"]
                if rid not in roster_detail:
                    roster_detail[rid] = {
                        "roster_id": rid,
                        "roster_number": trip.get("roster_number"),
                        "bus_id": trip.get("bus_id"),
                        "trips": [],
                        "plan_ask": 0, "plan_ssk": 0, "plan_revenue": 0, "plan_ridership": 0,
                        "actual_ask": 0, "actual_ssk": 0, "actual_revenue": 0, "actual_ridership": 0,
                        "trip_count": 0, "planned_km": 0,
                    }
                rd = roster_detail[rid]
                trip_entry = {
                    "trip_number": trip["trip_number"],
                    "route_name": route_name,
                    "route_id": route_id,
                    "plan_type": (trip.get("plan_type") or "Ops").strip(),
                    "start_time": trip.get("start_time"),
                    "km": _safe_round(trip["km_running"], 2),
                    "plan_ask": _safe_round(plan_ask, 2),
                    "plan_ssk": _safe_round(plan_ssk, 2),
                    "plan_revenue": _safe_round(plan_rev, 2),
                    "plan_ridership": _safe_round(plan_rider, 0),
                }
                if actual_trip:
                    trip_entry["actual_ask"] = _safe_round(actual_trip["ask_total"], 2)
                    trip_entry["actual_ssk"] = _safe_round(actual_trip["total_ssk"], 2)
                    trip_entry["actual_revenue"] = _safe_round(actual_trip["total_revenue"], 2)
                    trip_entry["actual_ridership"] = _safe_round(actual_trip["total_ridership"], 0)
                    rd["actual_ask"] += actual_trip["ask_total"]
                    rd["actual_ssk"] += actual_trip["total_ssk"]
                    rd["actual_revenue"] += actual_trip["total_revenue"]
                    rd["actual_ridership"] += actual_trip["total_ridership"]
                rd["trips"].append(trip_entry)
                rd["plan_ask"] += plan_ask
                rd["plan_ssk"] += plan_ssk
                rd["plan_revenue"] += plan_rev
                rd["plan_ridership"] += plan_rider
                rd["trip_count"] += 1
                rd["planned_km"] += trip["km_running"]

            rosters_list = []
            for rd in sorted(roster_detail.values(), key=lambda r: r.get("roster_number") or ""):
                rosters_list.append({
                    "roster_id": rd["roster_id"],
                    "roster_number": rd["roster_number"],
                    "bus_id": rd["bus_id"],
                    "trip_count": rd["trip_count"],
                    "planned_km": _safe_round(rd["planned_km"], 2),
                    "plan_ask": _safe_round(rd["plan_ask"], 2),
                    "plan_ssk": _safe_round(rd["plan_ssk"], 2),
                    "plan_revenue": _safe_round(rd["plan_revenue"], 2),
                    "plan_ridership": _safe_round(rd["plan_ridership"], 0),
                    "actual_ask": _safe_round(rd["actual_ask"], 2),
                    "actual_ssk": _safe_round(rd["actual_ssk"], 2),
                    "actual_revenue": _safe_round(rd["actual_revenue"], 2),
                    "actual_ridership": _safe_round(rd["actual_ridership"], 0),
                    "trips": rd["trips"],
                })
            day_entry["rosters"] = rosters_list

        # ── Forecast days (or plan mode) ──
        if not use_actual:
            day_entry["source"] = "forecast"
            planned_trips = _get_trips_for_date(trips_lookup, d, day_type)

            day_ask = 0
            day_ssk = 0
            day_revenue = 0
            day_ridership = 0
            day_trips = 0
            day_planned_km = 0
            ops_roster_ids = set()  # count rosters with ops trips (= buses deployed)
            non_ops_km = 0
            non_ops_trips = 0

            day_cat_totals = {cat: defaultdict(float) for cat in ALL_CATEGORIES}
            roster_detail = {}  # roster_id -> {roster_number, bus_id, trips: [...]}

            for trip in planned_trips:
                route_name = trip["route_name"]
                trip_plan_type = (trip.get("plan_type") or "Ops").strip()
                is_ops = trip_plan_type == "Ops"
                info = map_route_name(route_name) if route_name else None
                route_id = info["route_id"] if info else None
                length_cat = info["length_category"] if info else "Short"
                km_running = trip["km_running"]

                if is_ops:
                    day_planned_km += trip["km_running"]
                    day_trips += 1
                    ops_roster_ids.add(trip["roster_id"])
                else:
                    non_ops_km += trip["km_running"]
                    non_ops_trips += 1

                # Determine peak/offpeak from trip_number (odd=peak by convention, or default peak)
                try:
                    trip_num = int(trip["trip_number"])
                    is_peak = True  # Default: most trips are peak
                except (ValueError, TypeError):
                    is_peak = True

                cat = classify_trip(length_cat, is_peak, day_type)

                # Only look up historical averages for ops trips
                if is_ops:
                    hist = _find_slot_match(
                        slot_averages=hist_data["slot"],
                        daily_averages=hist_data["daily"],
                        route_id=route_id,
                        dow=dow,
                        start_hour=trip.get("start_hour"),
                        length_category=length_cat,
                    )
                    if hist:
                        trip_rev = _safe_float(hist["avg_revenue_per_trip"])
                        trip_ssk = _safe_float(hist["avg_ssk_per_trip"])
                        trip_ask = _safe_float(hist["avg_ask_per_trip"])
                        trip_rider = _safe_float(hist["avg_ridership_per_trip"])
                    else:
                        trip_rev = trip_ssk = trip_ask = trip_rider = 0
                else:
                    # Non-ops trips: no revenue/SSK forecast
                    trip_rev = trip_ssk = trip_ask = trip_rider = 0

                # Accumulate roster-level detail
                rid = trip["roster_id"]
                if rid not in roster_detail:
                    roster_detail[rid] = {
                        "roster_id": rid,
                        "roster_number": trip.get("roster_number"),
                        "bus_id": trip.get("bus_id"),
                        "trips": [],
                        "total_ask": 0, "total_ssk": 0,
                        "total_revenue": 0, "total_ridership": 0,
                        "trip_count": 0, "planned_km": 0,
                    }
                rd = roster_detail[rid]
                rd["trips"].append({
                    "trip_number": trip["trip_number"],
                    "route_name": route_name,
                    "route_id": route_id,
                    "plan_type": trip_plan_type,
                    "start_time": trip.get("start_time"),
                    "category": cat,
                    "ask": _safe_round(trip_ask, 2),
                    "ssk": _safe_round(trip_ssk, 2),
                    "revenue": _safe_round(trip_rev, 2),
                    "ridership": _safe_round(trip_rider, 0),
                    "km": _safe_round(trip["km_running"], 2),
                })
                rd["total_ask"] += trip_ask
                rd["total_ssk"] += trip_ssk
                rd["total_revenue"] += trip_rev
                rd["total_ridership"] += trip_rider
                rd["trip_count"] += 1
                rd["planned_km"] += trip["km_running"]

                # Only ops trips contribute to day-level forecast metrics
                if is_ops:
                    day_ask += trip_ask
                    day_ssk += trip_ssk
                    day_revenue += trip_rev
                    day_ridership += trip_rider

                    day_cat_totals[cat]["ask_total"] += trip_ask
                    day_cat_totals[cat]["total_ssk"] += trip_ssk
                    day_cat_totals[cat]["total_revenue"] += trip_rev
                    day_cat_totals[cat]["total_ridership"] += trip_rider
                    day_cat_totals[cat]["trips"] += 1
                    day_cat_totals[cat]["planned_km"] += trip["km_running"]
                    day_cat_totals[cat]["bus_count"] = len(ops_roster_ids)

            rev_ex = day_revenue / 1.05
            day_entry["ask_total"] = _safe_round(day_ask, 2)
            day_entry["total_ssk"] = _safe_round(day_ssk, 2)
            day_entry["total_ridership"] = _safe_round(day_ridership, 0)
            day_entry["total_revenue"] = _safe_round(day_revenue, 2)
            day_entry["revenue_ex_gst"] = _safe_round(rev_ex, 2)
            day_entry["trips"] = day_trips
            day_entry["bus_count"] = len(ops_roster_ids)
            day_entry["planned_km"] = _safe_round(day_planned_km, 2)
            day_entry["ssk_pct"] = _safe_round(day_ssk / day_ask, 4) if day_ask > 0 else 0
            day_entry["fare_per_km_ex_gst"] = _safe_round(rev_ex / day_ssk, 2) if day_ssk > 0 else 0

            # Non-ops summary
            if non_ops_trips > 0:
                day_entry["non_ops"] = {
                    "trip_count": non_ops_trips,
                    "planned_km": _safe_round(non_ops_km, 2),
                }

            # Roster-level breakdown
            rosters_list = []
            for rd in sorted(roster_detail.values(), key=lambda r: r.get("roster_number") or ""):
                r_rev = rd["total_revenue"]
                r_rev_ex = r_rev / 1.05
                r_ssk = rd["total_ssk"]
                r_ask = rd["total_ask"]
                rosters_list.append({
                    "roster_id": rd["roster_id"],
                    "roster_number": rd["roster_number"],
                    "bus_id": rd["bus_id"],
                    "trip_count": rd["trip_count"],
                    "planned_km": _safe_round(rd["planned_km"], 2),
                    "ask_total": _safe_round(r_ask, 2),
                    "total_ssk": _safe_round(r_ssk, 2),
                    "ssk_pct": _safe_round(r_ssk / r_ask, 4) if r_ask > 0 else 0,
                    "total_revenue": _safe_round(r_rev, 2),
                    "revenue_ex_gst": _safe_round(r_rev_ex, 2),
                    "fare_per_km_ex_gst": _safe_round(r_rev_ex / r_ssk, 2) if r_ssk > 0 else 0,
                    "total_ridership": _safe_round(rd["total_ridership"], 0),
                    "trips": rd["trips"],
                })
            day_entry["rosters"] = rosters_list

            day_entry["categories"] = {}
            for cat in ALL_CATEGORIES:
                ct = day_cat_totals[cat]
                rev = _safe_float(ct["total_revenue"])
                rev_ex_c = rev / 1.05
                ssk = _safe_float(ct["total_ssk"])
                ask = _safe_float(ct["ask_total"])
                day_entry["categories"][cat] = {
                    "ask_total": _safe_round(ask, 2),
                    "total_ssk": _safe_round(ssk, 2),
                    "ssk_pct": _safe_round(ssk / ask, 4) if ask > 0 else 0,
                    "total_revenue": _safe_round(rev, 2),
                    "revenue_ex_gst": _safe_round(rev_ex_c, 2),
                    "fare_per_km_ex_gst": _safe_round(rev_ex_c / ssk, 2) if ssk > 0 else 0,
                    "trips": _safe_float(ct["trips"]),
                    "total_ridership": _safe_round(_safe_float(ct["total_ridership"]), 0),
                    "planned_km": _safe_round(_safe_float(ct.get("planned_km", 0)), 2),
                }
                for k, v in ct.items():
                    if k != "bus_count":
                        category_totals[cat][k] += v

            overall_totals["ask_total"] += _safe_float(day_ask)
            overall_totals["total_ssk"] += _safe_float(day_ssk)
            overall_totals["total_revenue"] += _safe_float(day_revenue)
            overall_totals["total_ridership"] += _safe_float(day_ridership)
            overall_totals["trips"] += day_trips
            overall_totals["planned_km"] += _safe_float(day_planned_km)
            overall_totals["bus_count"] += len(ops_roster_ids)

        # Buffer roster summary for this day
        buffer_trips = _get_trips_for_date(buffer_lookup, d, day_type)
        if buffer_trips:
            buffer_roster_ids_today = set()
            buffer_bus_ids = set()
            for bt in buffer_trips:
                buffer_roster_ids_today.add(bt["roster_id"])
                if bt.get("bus_id"):
                    buffer_bus_ids.add(bt["bus_id"])
            day_entry["buffer"] = {
                "roster_count": len(buffer_roster_ids_today),
                "bus_count": len(buffer_bus_ids),
                "trip_count": len(buffer_trips),
            }

        daily.append(day_entry)

    # ── Build scorecard rollups ──

    def _build_rollup(totals: dict, day_count: int) -> dict:
        ask = _safe_float(totals.get("ask_total", 0))
        ssk = _safe_float(totals.get("total_ssk", 0))
        rev = _safe_float(totals.get("total_revenue", 0))
        rev_ex = rev / 1.05
        planned_km = _safe_float(totals.get("planned_km", 0))
        bus_count = _safe_float(totals.get("bus_count", 0))
        bus_days = bus_count
        trips = _safe_float(totals.get("trips", 0))

        return {
            "ssk_pct": _safe_round(ssk / ask * 100, 2) if ask > 0 else 0,
            "fare_per_km_ex_gst": _safe_round(rev_ex / ssk, 2) if ssk > 0 else 0,
            "km_per_bus_per_day": _safe_round(planned_km / bus_days, 2) if bus_days > 0 else 0,
            "bus_count": _safe_round(bus_days / day_count, 1) if day_count > 0 else 0,
            "total_revenue": _safe_round(rev, 0),
            "revenue_ex_gst": _safe_round(rev_ex, 0),
            "total_ask": _safe_round(ask, 0),
            "total_ssk": _safe_round(ssk, 0),
            "total_ridership": _safe_round(_safe_float(totals.get("total_ridership", 0)), 0),
            "total_trips": _safe_round(trips, 0),
            "total_planned_km": _safe_round(planned_km, 0),
            "days": day_count,
        }

    scorecard = {
        "overall": _build_rollup(overall_totals, days_in_month),
    }
    for cat in ALL_CATEGORIES:
        scorecard[cat] = _build_rollup(category_totals[cat], days_in_month)

    # ── Weekly rollups ──
    weekly = []
    for wk in range(1, 6):
        wk_start = (wk - 1) * 7
        wk_end = min(wk * 7, days_in_month)
        if wk_start >= days_in_month:
            break
        wk_days = daily[wk_start:wk_end]
        wk_totals = defaultdict(float)
        wk_cat_totals = {cat: defaultdict(float) for cat in ALL_CATEGORIES}

        for d_entry in wk_days:
            wk_totals["ask_total"] += d_entry.get("ask_total", 0)
            wk_totals["total_ssk"] += d_entry.get("total_ssk", 0)
            wk_totals["total_revenue"] += d_entry.get("total_revenue", 0)
            wk_totals["total_ridership"] += d_entry.get("total_ridership", 0)
            wk_totals["trips"] += d_entry.get("trips", 0)
            wk_totals["planned_km"] += d_entry.get("planned_km", 0)
            wk_totals["bus_count"] += d_entry.get("bus_count", 0)

            for cat in ALL_CATEGORIES:
                cat_data = d_entry.get("categories", {}).get(cat, {})
                for k in ("ask_total", "total_ssk", "total_revenue", "total_ridership", "trips", "planned_km"):
                    wk_cat_totals[cat][k] += cat_data.get(k, 0)

        wk_entry = {"week": wk, "overall": _build_rollup(wk_totals, len(wk_days))}
        for cat in ALL_CATEGORIES:
            wk_entry[cat] = _build_rollup(wk_cat_totals[cat], len(wk_days))
        weekly.append(wk_entry)

    return {
        "scorecard": scorecard,
        "weekly": weekly,
        "daily": daily,
        "metadata": {
            "month": month,
            "mode": mode,
            "lookback_weeks": lookback_weeks,
            "actual_days": actual_day_count,
            "forecast_days": days_in_month - actual_day_count,
            "unmapped_routes": get_unmapped_routes(),
            "buffer_rosters": len(set(t["roster_id"] for trips in buffer_lookup.values() for t in trips)),
        },
    }
