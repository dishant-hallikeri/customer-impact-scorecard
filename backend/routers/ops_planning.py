import io
import re
import logging
from datetime import date, timedelta
from typing import Optional

import pandas as pd
from fastapi import APIRouter, Query, UploadFile, File, HTTPException
from fastapi.responses import StreamingResponse

from ops_db import run_ops_query, run_ops_write, run_ops_write_many, run_ops_transaction, _sanitize_for_json
from models.ops_requests import (
    CreateBusRequest, UpdateBusRequest, CreateDriverRequest, UpdateDriverRequest,
    CreateRosterRequest, UpdateRosterRequest, CreateTripRequest,
    UpdateAssignmentRequest, BulkAttendanceRequest, UpdateAttendanceRequest,
)
from queries.ops_planning import (
    LIST_BUSES, BUS_DASHBOARD, BUS_BY_TYPE, BUS_BY_OPERATOR, BUS_HISTORY,
    INSERT_BUS, UPDATE_BUS, DELETE_BUS, INSERT_BUS_STATUS_LOG,
    LIST_DRIVERS, INSERT_DRIVER, UPDATE_DRIVER, DELETE_DRIVER, UPDATE_DRIVER_STATUS,
    LIST_ATTENDANCE, ATTENDANCE_SUMMARY, INSERT_ATTENDANCE, UPDATE_ATTENDANCE,
    LIST_ROSTERS, ROSTER_BY_ID, ROSTER_TRIPS, INSERT_ROSTER, UPDATE_ROSTER, DELETE_ROSTER,
    INSERT_TRIP, UPDATE_TRIP, DELETE_TRIP, ROSTER_SUMMARY,
    ACTIVATE_ROSTER, ARCHIVE_ROSTER, CLONE_ROSTER, CLONE_TRIPS,
    ROSTER_METRICS, ROUTE_BREAKDOWN, ROUTE_ROSTERS,
    MASTER_SHEET, INSERT_DAILY_ASSIGNMENT, UPDATE_DAILY_ASSIGNMENT, MASTER_SHEET_SUMMARY,
)

router = APIRouter(prefix="/api/ops-plan", tags=["ops-planning"])
logger = logging.getLogger("ops-planning")


def _parse_date(date_str: str) -> date:
    """Parse and validate an ISO date string, returning 400 on invalid format."""
    try:
        return date.fromisoformat(date_str)
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail=f"Invalid date format: {date_str}. Expected YYYY-MM-DD.")


def _records(df):
    """Convert DataFrame to list of dicts, replacing NaN with None."""
    return _sanitize_for_json(df.to_dict(orient="records")) if not df.empty else []


def resolve_day_type(target_date: date) -> str:
    """Resolve date to Mumbai ops day type."""
    dow = target_date.weekday()
    if dow == 6:
        return "sunday"
    if dow == 5:
        week_num = (target_date.day - 1) // 7 + 1
        return "saturday_135" if week_num in (1, 3, 5) else "saturday_24"
    return "weekday"


# ── Health ──

@router.get("/health")
def ops_health():
    return {"status": "ok", "module": "ops-planning"}


# ════════════════════════════════════════════
#  BUS LIFECYCLE
# ════════════════════════════════════════════

@router.get("/buses")
def list_buses(
    status: Optional[str] = None,
    bus_type: Optional[str] = None,
    operator: Optional[str] = None,
):
    df = run_ops_query(LIST_BUSES)
    if df.empty:
        return {"buses": []}
    if status:
        df = df[df["status"] == status]
    if bus_type:
        df = df[df["bus_type"] == bus_type]
    if operator:
        df = df[df["operator"] == operator]
    return {"buses": _records(df)}


@router.get("/buses/dashboard")
def bus_dashboard():
    summary = run_ops_query(BUS_DASHBOARD)
    by_type = run_ops_query(BUS_BY_TYPE)
    by_operator = run_ops_query(BUS_BY_OPERATOR)
    return {
        "summary": _records(summary)[0] if not summary.empty else {},
        "by_type": _records(by_type),
        "by_operator": _records(by_operator),
    }


@router.post("/buses")
def create_bus(body: CreateBusRequest):
    bus_id = run_ops_write(INSERT_BUS, (
        body.bus_number, body.bus_type, body.operator,
        body.night_halt, body.charging_station, body.parking_station,
        body.status, body.night_soc, body.charging_location,
        body.charging_time_mins,
    ))
    run_ops_write(INSERT_BUS_STATUS_LOG, (bus_id, body.status, "Initial status"))
    logger.info("Created bus %s (id=%s)", body.bus_number, bus_id)
    return {"id": bus_id}


@router.put("/buses/{bus_id}")
def update_bus(bus_id: int, body: UpdateBusRequest):
    old = run_ops_query("SELECT status FROM buses WHERE id = %s", (bus_id,))
    if not old.empty and body.status and old.iloc[0]["status"] != body.status:
        run_ops_write(INSERT_BUS_STATUS_LOG, (bus_id, body.status, body.notes or ""))

    run_ops_write(UPDATE_BUS, (
        body.bus_number, body.bus_type, body.operator,
        body.night_halt, body.charging_station, body.parking_station,
        body.status, body.night_soc, body.charging_location,
        body.charging_time_mins, bus_id,
    ))
    return {"updated": True}


@router.delete("/buses/{bus_id}")
def delete_bus(bus_id: int):
    run_ops_write(DELETE_BUS, (bus_id,))
    return {"deleted": True}


@router.get("/buses/{bus_id}/history")
def bus_history(bus_id: int):
    df = run_ops_query(BUS_HISTORY, (bus_id,))
    return {"history": _records(df) if not df.empty else []}


# ════════════════════════════════════════════
#  DRIVERS
# ════════════════════════════════════════════

@router.get("/drivers")
def list_drivers(status: Optional[str] = None):
    df = run_ops_query(LIST_DRIVERS)
    if df.empty:
        return {"drivers": []}
    if status:
        df = df[df["status"] == status]
    records = _records(df)
    return {"drivers": records}


@router.post("/drivers")
def create_driver(body: CreateDriverRequest):
    driver_id = run_ops_write(INSERT_DRIVER, (body.name, body.mobile))
    return {"id": driver_id}


@router.put("/drivers/{driver_id}")
def update_driver(driver_id: int, body: UpdateDriverRequest):
    run_ops_write(UPDATE_DRIVER, (body.name, body.mobile, driver_id))
    return {"updated": True}


@router.put("/drivers/{driver_id}/status")
def update_driver_status(driver_id: int, body: dict):
    new_status = body.get("status", "active")
    run_ops_write(UPDATE_DRIVER_STATUS, (new_status, driver_id))
    return {"updated": True}


@router.post("/drivers/refresh-active")
def refresh_active_drivers():
    """Mark drivers assigned to active rosters as active, others as inactive."""
    run_ops_write("""
        UPDATE drivers SET status = 'inactive', updated_at = CURRENT_TIMESTAMP
        WHERE status != 'inactive' AND id NOT IN (
            SELECT DISTINCT driver_id FROM rosters WHERE driver_id IS NOT NULL AND status = 'active'
        )
    """)
    run_ops_write("""
        UPDATE drivers SET status = 'active', updated_at = CURRENT_TIMESTAMP
        WHERE id IN (
            SELECT DISTINCT driver_id FROM rosters WHERE driver_id IS NOT NULL AND status = 'active'
        ) AND (status IS NULL OR status != 'active')
    """)
    active = run_ops_query("SELECT COUNT(*) AS cnt FROM drivers WHERE status = 'active'")
    inactive = run_ops_query("SELECT COUNT(*) AS cnt FROM drivers WHERE status = 'inactive'")
    return {
        "active": int(active.iloc[0]["cnt"]) if not active.empty else 0,
        "inactive": int(inactive.iloc[0]["cnt"]) if not inactive.empty else 0,
    }


@router.delete("/drivers/{driver_id}")
def delete_driver(driver_id: int):
    run_ops_write(DELETE_DRIVER, (driver_id,))
    return {"deleted": True}


# ════════════════════════════════════════════
#  DRIVER ATTENDANCE
# ════════════════════════════════════════════

@router.get("/attendance")
def list_attendance(date: str = Query(...)):
    _parse_date(date)
    df = run_ops_query(LIST_ATTENDANCE, (date,))
    return {"attendance": _records(df) if not df.empty else []}


@router.get("/attendance/summary")
def attendance_summary(start_date: str = Query(...), end_date: str = Query(...)):
    _parse_date(start_date)
    _parse_date(end_date)
    df = run_ops_query(ATTENDANCE_SUMMARY, (start_date, end_date))
    return {"summary": _records(df) if not df.empty else []}


@router.post("/attendance")
def bulk_mark_attendance(body: BulkAttendanceRequest):
    params_list = [
        (r.driver_id, r.date, r.shift, r.status,
         r.steering_duty, r.driver_seq, r.roster_id)
        for r in body.records
    ]
    run_ops_write_many(INSERT_ATTENDANCE, params_list)
    return {"created": len(params_list)}


@router.put("/attendance/{record_id}")
def update_attendance(record_id: int, body: UpdateAttendanceRequest):
    run_ops_write(UPDATE_ATTENDANCE, (
        body.shift, body.status, body.steering_duty,
        body.driver_seq, body.roster_id, record_id,
    ))
    return {"updated": True}


# ════════════════════════════════════════════
#  ROSTERS
# ════════════════════════════════════════════

@router.get("/rosters")
def list_rosters(
    plan_date: Optional[str] = None,
    day_category: Optional[str] = None,
    plan_type: Optional[str] = None,
    status: Optional[str] = None,
    roster_type: Optional[str] = None,
    route: Optional[str] = None,
):
    sql = LIST_ROSTERS
    params = []
    if plan_date:
        sql += " AND r.plan_date = %s"
        params.append(plan_date)
    if day_category:
        sql += " AND r.day_category = %s"
        params.append(day_category)
    if plan_type:
        sql += " AND r.plan_type = %s"
        params.append(plan_type)
    if status:
        sql += " AND r.status = %s"
        params.append(status)
    if roster_type:
        sql += " AND r.roster_type = %s"
        params.append(roster_type)
    if route:
        sql += " AND r.primary_route ILIKE %s"
        params.append(f"%{route}%")
    sql += " ORDER BY r.roster_number::int"
    df = run_ops_query(sql, tuple(params) if params else None)
    if df.empty:
        return {"rosters": []}

    # Attach trips for each roster
    roster_ids = df["id"].tolist()
    if roster_ids:
        placeholders = ",".join(["%s"] * len(roster_ids))
        trips_df = run_ops_query(
            f"SELECT * FROM trips WHERE roster_id IN ({placeholders}) ORDER BY COALESCE(sequence, trip_number::int)",
            tuple(roster_ids),
        )
        trips_by_roster = {}
        if not trips_df.empty:
            all_trips = _records(trips_df)
            for t in all_trips:
                trips_by_roster.setdefault(t["roster_id"], []).append(t)

        records = _records(df)
        for rec in records:
            rec["trips"] = trips_by_roster.get(rec["id"], [])
        return {"rosters": records}

    return {"rosters": _records(df)}


@router.get("/rosters/summary")
def roster_summary(
    plan_date: Optional[str] = None,
    day_category: Optional[str] = None,
    status: Optional[str] = None,
    roster_type: Optional[str] = None,
):
    sql = ROSTER_SUMMARY
    params = []
    if plan_date:
        sql += " AND r.plan_date = %s"
        params.append(plan_date)
    if day_category:
        sql += " AND r.day_category = %s"
        params.append(day_category)
    if status:
        sql += " AND r.status = %s"
        params.append(status)
    if roster_type:
        sql += " AND r.roster_type = %s"
        params.append(roster_type)
    df = run_ops_query(sql, tuple(params) if params else None)
    return _records(df)[0] if not df.empty else {}


@router.get("/rosters/{roster_id}")
def get_roster(roster_id: int):
    roster_df = run_ops_query(ROSTER_BY_ID, (roster_id,))
    if roster_df.empty:
        raise HTTPException(status_code=404, detail="Roster not found")
    trips_df = run_ops_query(ROSTER_TRIPS, (roster_id,))
    result = _records(roster_df)[0]
    result["trips"] = _records(trips_df) if not trips_df.empty else []
    return result


@router.post("/rosters")
def create_roster(body: CreateRosterRequest):
    roster_id = run_ops_write(INSERT_ROSTER, (
        body.roster_number, body.plan_type, body.bus_id,
        body.driver_id, body.ops_days, body.plan_date,
        body.day_category, body.shift,
        body.status, body.roster_type,
        body.label, body.night_halt,
        body.charging_location, body.charging_time_mins,
        body.charging_window, body.effective_from,
        body.effective_until, body.primary_route,
        body.notes,
    ))
    for trip in body.trips:
        t = trip if isinstance(trip, dict) else trip.dict()
        run_ops_write(INSERT_TRIP, (
            roster_id, t.get("trip_number"), t.get("route_name"),
            t.get("plan_type"),
            t.get("start_point"), t.get("end_point"),
            t.get("start_time"), t.get("end_time"),
            t.get("travel_time_mins"), t.get("km_running"),
            t.get("dead_km"), t.get("total_km"),
            t.get("halt_time_mins"), t.get("total_halt_mins"),
            t.get("next_available"), t.get("sequence"),
        ))
    logger.info("Created roster %s (id=%s)", body.roster_number, roster_id)
    return {"id": roster_id}


@router.put("/rosters/{roster_id}")
def update_roster(roster_id: int, body: UpdateRosterRequest):
    run_ops_write(UPDATE_ROSTER, (
        body.roster_number, body.plan_type, body.bus_id,
        body.driver_id, body.ops_days, body.plan_date,
        body.day_category, body.shift,
        body.status, body.roster_type, body.label,
        body.night_halt, body.charging_location,
        body.charging_time_mins, body.charging_window,
        body.effective_from, body.effective_until,
        body.primary_route, body.notes,
        roster_id,
    ))
    return {"updated": True}


@router.delete("/rosters/{roster_id}")
def delete_roster(roster_id: int):
    run_ops_write(DELETE_ROSTER, (roster_id,))
    return {"deleted": True}


# ── Roster Lifecycle ──

@router.post("/rosters/{roster_id}/activate")
def activate_roster(roster_id: int):
    run_ops_write(ACTIVATE_ROSTER, (roster_id,))
    return {"activated": True}


@router.post("/rosters/{roster_id}/archive")
def archive_roster(roster_id: int):
    run_ops_write(ARCHIVE_ROSTER, (roster_id,))
    return {"archived": True}


@router.post("/rosters/{roster_id}/clone")
def clone_roster(roster_id: int):
    existing = run_ops_query(ROSTER_BY_ID, (roster_id,))
    if existing.empty:
        raise HTTPException(status_code=404, detail="Roster not found")
    new_id = run_ops_write(CLONE_ROSTER, (roster_id,))
    run_ops_write(CLONE_TRIPS, (new_id, roster_id))
    return {"id": new_id, "cloned_from": roster_id}


@router.get("/rosters/{roster_id}/metrics")
def roster_metrics(roster_id: int):
    df = run_ops_query(ROSTER_METRICS, (roster_id,))
    if df.empty:
        return {}
    result = _records(df)[0]
    # Estimate duty hours from first_start to last_end
    try:
        start = result.get("first_start", "")
        end = result.get("last_end", "")
        if start and end:
            sh, sm = map(int, start.split(":"))
            eh, em = map(int, end.split(":"))
            duty_mins = (eh * 60 + em) - (sh * 60 + sm)
            if duty_mins < 0:
                duty_mins += 24 * 60
            result["estimated_duty_hours"] = round(duty_mins / 60, 1)
    except (ValueError, AttributeError):
        pass
    return result


# ── Trips (individual CRUD) ──

@router.post("/rosters/{roster_id}/trips")
def add_trip(roster_id: int, body: CreateTripRequest):
    trip_id = run_ops_write(INSERT_TRIP, (
        roster_id, body.trip_number, body.route_name,
        body.plan_type,
        body.start_point, body.end_point,
        body.start_time, body.end_time,
        body.travel_time_mins, body.km_running,
        body.dead_km, body.total_km,
        body.halt_time_mins, body.total_halt_mins,
        body.next_available, body.sequence,
    ))
    return {"id": trip_id}


@router.put("/trips/{trip_id}")
def update_trip(trip_id: int, body: CreateTripRequest):
    run_ops_write(UPDATE_TRIP, (
        body.trip_number, body.route_name,
        body.plan_type,
        body.start_point, body.end_point,
        body.start_time, body.end_time,
        body.travel_time_mins, body.km_running,
        body.dead_km, body.total_km,
        body.halt_time_mins, body.total_halt_mins,
        body.next_available, body.sequence, trip_id,
    ))
    return {"updated": True}


@router.delete("/trips/{trip_id}")
def delete_trip(trip_id: int):
    run_ops_write(DELETE_TRIP, (trip_id,))
    return {"deleted": True}


# ════════════════════════════════════════════
#  ROUTE BREAKDOWN
# ════════════════════════════════════════════

@router.get("/routes")
def route_breakdown(roster_type: Optional[str] = None, search: Optional[str] = None):
    df = run_ops_query(ROUTE_BREAKDOWN)
    if df.empty:
        return {"routes": []}
    records = _records(df)
    if roster_type:
        # Re-query with filter
        sql = """
            SELECT t.route_name, COUNT(DISTINCT r.id) AS roster_count,
                   COUNT(DISTINCT r.bus_id) AS bus_count, COUNT(t.id) AS total_trips,
                   COALESCE(SUM(t.total_km), 0) AS total_km,
                   COALESCE(SUM(t.km_running), 0) AS running_km,
                   COALESCE(SUM(t.dead_km), 0) AS dead_km
            FROM trips t JOIN rosters r ON r.id = t.roster_id
            WHERE t.route_name IS NOT NULL AND r.roster_type = %s
            GROUP BY t.route_name ORDER BY t.route_name
        """
        df = run_ops_query(sql, (roster_type,))
        records = _records(df)
    if search:
        records = [r for r in records if search.lower() in (r.get("route_name") or "").lower()]
    return {"routes": records}


@router.get("/routes/{route_name}/rosters")
def route_rosters(route_name: str):
    df = run_ops_query(ROUTE_ROSTERS, (route_name,))
    return {"rosters": _records(df) if not df.empty else []}


# ════════════════════════════════════════════
#  MASTER SHEET
# ════════════════════════════════════════════

@router.get("/master-sheet")
def get_master_sheet(target_date: str = Query(...)):
    parsed_date = _parse_date(target_date)
    day_type = resolve_day_type(parsed_date)

    # Check if assignments exist for this date
    df = run_ops_query(MASTER_SHEET, (target_date,))
    summary_df = run_ops_query(MASTER_SHEET_SUMMARY, (target_date,))

    # Get trip details per roster for the master sheet (mirrors roster list)
    assignments = _records(df) if not df.empty else []
    if assignments:
        roster_ids = [a["roster_id"] for a in assignments]
        placeholders = ",".join(["%s"] * len(roster_ids))

        # Full trip list per roster
        trips_df = run_ops_query(
            f"SELECT * FROM trips WHERE roster_id IN ({placeholders}) ORDER BY COALESCE(sequence, 0), trip_number",
            tuple(roster_ids),
        )
        trips_by_roster = {}
        if not trips_df.empty:
            all_trips = _records(trips_df)
            for t in all_trips:
                trips_by_roster.setdefault(t["roster_id"], []).append(t)

        for a in assignments:
            trips = trips_by_roster.get(a["roster_id"], [])
            a["trips"] = trips
            a["trip_count"] = len(trips)
            a["total_km"] = sum(t.get("total_km") or 0 for t in trips)
            a["dead_km"] = sum(t.get("dead_km") or 0 for t in trips)
            a["running_km"] = sum(t.get("km_running") or 0 for t in trips)
            a["first_trip"] = trips[0]["start_time"] if trips else None
            a["last_trip"] = trips[-1]["end_time"] if trips else None
            a["routes"] = list(set(t["route_name"] for t in trips if t.get("route_name")))

    return {
        "date": target_date,
        "day_type": day_type,
        "assignments": assignments,
        "summary": _records(summary_df)[0] if not summary_df.empty else {},
    }


@router.post("/master-sheet/generate")
def generate_master_sheet(target_date: str = Query(...)):
    """Auto-generate daily assignments from active rosters matching the day type."""
    parsed_date = _parse_date(target_date)
    day_type = resolve_day_type(parsed_date)

    # Find active rosters for this day type
    # Weekday = all active rosters (all are weekday rosters)
    # Saturday 1/3/5 = rosters where runs_sat_135 = true
    # Saturday 2/4 = rosters where runs_sat_24 = true
    # Sunday = rosters where runs_sunday = true
    if day_type == "weekday":
        weekend_filter = ""  # all active rosters run on weekdays
    elif day_type == "saturday_135":
        weekend_filter = "AND r.runs_sat_135 = true"
    elif day_type == "saturday_24":
        weekend_filter = "AND r.runs_sat_24 = true"
    elif day_type == "sunday":
        weekend_filter = "AND r.runs_sunday = true"
    else:
        weekend_filter = ""

    sql = f"""
        SELECT r.id, r.bus_id, r.driver_id, r.roster_type, r.roster_number
        FROM rosters r
        WHERE r.status = 'active'
          {weekend_filter}
          AND (r.effective_from IS NULL OR r.effective_from <= %s)
          AND (r.effective_until IS NULL OR r.effective_until >= %s)
    """
    rosters_df = run_ops_query(sql, (target_date, target_date))

    # Also get ad-hoc rosters for this specific date
    adhoc_sql = """
        SELECT r.id, r.bus_id, r.driver_id, r.roster_type, r.roster_number
        FROM rosters r
        WHERE r.status = 'active'
          AND r.roster_type = 'adhoc'
          AND r.effective_from = %s
    """
    adhoc_df = run_ops_query(adhoc_sql, (target_date,))

    # Build set of ad-hoc roster numbers (already in the query — no extra N+1)
    adhoc_numbers = set()
    if not adhoc_df.empty:
        adhoc_numbers = set(adhoc_df["roster_number"].tolist())

    count = 0

    # Insert regular rosters (skip if ad-hoc override exists)
    if not rosters_df.empty:
        for _, row in rosters_df.iterrows():
            if row["roster_number"] in adhoc_numbers:
                continue
            run_ops_write(INSERT_DAILY_ASSIGNMENT, (
                target_date, int(row["id"]),
                int(row["bus_id"]) if pd.notna(row["bus_id"]) else None,
                int(row["driver_id"]) if pd.notna(row["driver_id"]) else None,
                "auto", None,
            ))
            count += 1

    # Insert ad-hoc rosters
    if not adhoc_df.empty:
        for _, row in adhoc_df.iterrows():
            run_ops_write(INSERT_DAILY_ASSIGNMENT, (
                target_date, int(row["id"]),
                int(row["bus_id"]) if pd.notna(row["bus_id"]) else None,
                int(row["driver_id"]) if pd.notna(row["driver_id"]) else None,
                "auto", "ad-hoc override",
            ))
            count += 1

    logger.info("Generated %d assignments for %s (day_type=%s)", count, target_date, day_type)
    return {"generated": count, "date": target_date, "day_type": day_type}


@router.put("/master-sheet/{assignment_id}")
def update_assignment(assignment_id: int, body: UpdateAssignmentRequest):
    run_ops_write(UPDATE_DAILY_ASSIGNMENT, (
        body.bus_id, body.driver_id, body.notes, assignment_id,
    ))
    return {"updated": True}


@router.get("/day-type")
def get_day_type(target_date: str = Query(...)):
    """Utility: resolve a date to its ops day type."""
    parsed = _parse_date(target_date)
    return {"date": target_date, "day_type": resolve_day_type(parsed)}


# ════════════════════════════════════════════
#  CSV IMPORT / EXPORT
# ════════════════════════════════════════════

def _parse_mins(val):
    if not val or not isinstance(val, str):
        return None
    m = re.search(r"(\d+)", val.strip())
    return int(m.group(1)) if m else None


def _parse_km(val):
    if not val or not isinstance(val, str):
        return None
    m = re.search(r"([\d.]+)", val.strip())
    return float(m.group(1)) if m else None


def _detect_weekend_availability(row):
    """Detect weekend availability from CSV columns.
    All rosters are weekday rosters. Weekend columns tell us if they ALSO run
    on Saturdays/Sundays. 'Non Ops' means doesn't run; anything else
    (Ops, Weekend, Buffer, Backup, Rental) means it runs.
    Returns (runs_sat_135, runs_sat_24, runs_sunday, sat_135_plan, sat_24_plan, sunday_plan)
    """
    sat_135_raw = str(row.get("1/3/5 Sat", "") or "").strip()
    sat_24_raw = str(row.get("2/4 Sat", "") or "").strip()
    sunday_raw = str(row.get("Every Sundays", "") or row.get("Sunday", "") or "").strip()

    runs_sat135 = sat_135_raw.lower() not in ("non ops", "")
    runs_sat24 = sat_24_raw.lower() not in ("non ops", "")
    runs_sunday = sunday_raw.lower() not in ("non ops", "")

    return (runs_sat135, runs_sat24, runs_sunday, sat_135_raw, sat_24_raw, sunday_raw)


@router.post("/import/csv")
async def import_csv(file: UploadFile = File(...)):
    """Import ops plan CSV. Creates buses, drivers, rosters, and trips."""
    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File too large. Maximum 10MB.")
    df = pd.read_csv(io.BytesIO(content), dtype=str)
    df.columns = [c.strip() for c in df.columns]
    df = df.map(lambda x: x.strip() if isinstance(x, str) else x)

    # Validate required columns
    required_cols = {"Roster", "Driver Name"}
    bus_col_candidates = {"Bus No.", "Bus No"}
    if not (required_cols <= set(df.columns)):
        missing = required_cols - set(df.columns)
        raise HTTPException(status_code=400, detail=f"Missing required columns: {', '.join(missing)}")
    if not (bus_col_candidates & set(df.columns)):
        raise HTTPException(status_code=400, detail="Missing bus column (expected 'Bus No.' or 'Bus No')")

    logger.info("CSV import: %d rows, columns: %s", len(df), list(df.columns))

    # ── Extract unique buses ──
    bus_col = "Bus No." if "Bus No." in df.columns else "Bus No"
    buses_df = df[[bus_col, "Type", "Operator", "Night Halt"]].drop_duplicates(subset=[bus_col])
    buses_df = buses_df[buses_df[bus_col].notna() & (buses_df[bus_col] != "")]

    charging_loc_col = "Charging Location" if "Charging Location" in df.columns else None
    charging_time_col = "Charging Time Including Travel Time" if "Charging Time Including Travel Time" in df.columns else None

    bus_id_map = {}
    for _, row in buses_df.iterrows():
        bus_num = row[bus_col]
        charging_loc = None
        charging_time = None
        if charging_loc_col:
            bus_rows = df[df[bus_col] == bus_num]
            cl = bus_rows[charging_loc_col].dropna()
            if not cl.empty:
                charging_loc = cl.iloc[0] if cl.iloc[0] else None
        if charging_time_col:
            bus_rows = df[df[bus_col] == bus_num]
            ct = bus_rows[charging_time_col].dropna()
            if not ct.empty:
                charging_time = _parse_mins(ct.iloc[0])

        try:
            bus_id = run_ops_write(INSERT_BUS, (
                bus_num, row.get("Type"), row.get("Operator"), row.get("Night Halt"),
                None, None, "Ops", None, charging_loc, charging_time,
            ))
        except Exception:
            existing = run_ops_query("SELECT id FROM buses WHERE bus_number = %s", (bus_num,))
            bus_id = existing.iloc[0]["id"] if not existing.empty else None
        bus_id_map[bus_num] = bus_id

    # ── Extract unique drivers ──
    driver_col = "Driver Name"
    mobile_col = "Driver Mob No." if "Driver Mob No." in df.columns else "Driver Mob No"
    drivers_df = df[[driver_col, mobile_col]].drop_duplicates(subset=[driver_col])
    drivers_df = drivers_df[drivers_df[driver_col].notna() & (drivers_df[driver_col] != "")]

    driver_id_map = {}
    for _, row in drivers_df.iterrows():
        name = row[driver_col]
        mobile = row.get(mobile_col)
        try:
            driver_id = run_ops_write(INSERT_DRIVER, (name, mobile))
        except Exception:
            existing = run_ops_query("SELECT id FROM drivers WHERE name = %s", (name,))
            driver_id = existing.iloc[0]["id"] if not existing.empty else None
        driver_id_map[name] = driver_id

    # ── Create rosters and trips ──
    roster_col = "Roster"
    plan_col = "Plan"
    ops_days_col = "Ops Days"
    shift_col = "Shift"

    grouped = df.groupby(roster_col, dropna=False)

    roster_count = 0
    trip_count = 0
    for roster_num, group in grouped:
        if not roster_num or pd.isna(roster_num):
            continue

        first = group.iloc[0]
        plan_type = first.get(plan_col) if plan_col in group.columns else None
        ops_days_val = first.get(ops_days_col) if ops_days_col in group.columns else None
        shift_val = first.get(shift_col) if shift_col in group.columns else None
        night_halt_val = first.get("Night Halt") if "Night Halt" in group.columns else None

        ops_days = None
        if ops_days_val:
            m = re.search(r"(\d+)", str(ops_days_val))
            if m:
                ops_days = int(m.group(1))

        # Take first non-empty bus and driver from the group
        bus_num = None
        driver_name = None
        for _, r in group.iterrows():
            if not bus_num and r.get(bus_col) and str(r[bus_col]).strip():
                bus_num = str(r[bus_col]).strip()
            if not driver_name and r.get(driver_col) and str(r[driver_col]).strip():
                driver_name = str(r[driver_col]).strip()
            if bus_num and driver_name:
                break

        bus_id = bus_id_map.get(bus_num)
        driver_id = driver_id_map.get(driver_name)

        # Weekend availability — all rosters are weekday, these flags indicate additional days
        runs_sat135, runs_sat24, runs_sunday, sat135_plan, sat24_plan, sunday_plan = _detect_weekend_availability(first)

        # Charging info at roster level
        charging_loc = None
        charging_time = None
        if charging_loc_col and charging_loc_col in group.columns:
            cl = group[charging_loc_col].dropna()
            if not cl.empty and cl.iloc[0]:
                charging_loc = cl.iloc[0]
        if charging_time_col and charging_time_col in group.columns:
            ct = group[charging_time_col].dropna()
            if not ct.empty:
                charging_time = _parse_mins(ct.iloc[0])

        # Primary route from first trip
        primary_route = first.get("Route Name")

        # Label: "Route R#"
        label = f"{primary_route} R{roster_num}" if primary_route else f"Roster {roster_num}"

        roster_id = run_ops_write(INSERT_ROSTER, (
            str(roster_num), plan_type, bus_id, driver_id, ops_days, None, "Weekday", shift_val,
            "active", "weekday", label, night_halt_val,
            charging_loc, charging_time, None,
            str(date.today()), None, primary_route, None,
            runs_sat135, runs_sat24, runs_sunday, sat135_plan, sat24_plan, sunday_plan,
        ))
        roster_count += 1

        seq = 1
        for _, trip_row in group.iterrows():
            trip_num = trip_row.get("Trip")
            route_name = trip_row.get("Route Name")
            if not trip_num or pd.isna(trip_num):
                continue

            start_time = trip_row.get("Start Time")
            end_time = trip_row.get("End Time")
            travel_time = _parse_mins(trip_row.get("Travel Time"))
            km_running = _parse_km(trip_row.get("KM Running"))
            dead_km = _parse_km(trip_row.get("Dead KM <> Trip") or trip_row.get("Dead KM Before Trip"))
            total_km = _parse_km(trip_row.get("Total KM") or trip_row.get("Total Est. KM"))
            halt_mins = _parse_mins(trip_row.get("Halt"))
            total_halt = _parse_mins(trip_row.get("Total Halt"))
            next_avail = trip_row.get("Next Available") or trip_row.get("Next Available Slot")

            start_point = trip_row.get("Start Point")
            end_point = trip_row.get("End Point")
            trip_plan_type = trip_row.get("Plan") or trip_row.get("Weekday Plan")

            run_ops_write(INSERT_TRIP, (
                roster_id, trip_num, route_name, trip_plan_type,
                start_point, end_point,
                start_time, end_time, travel_time, km_running, dead_km, total_km,
                halt_mins, total_halt, next_avail, seq,
            ))
            trip_count += 1
            seq += 1

    return {
        "imported": True,
        "buses": len(bus_id_map),
        "drivers": len(driver_id_map),
        "rosters": roster_count,
        "trips": trip_count,
    }


@router.post("/wipe")
def wipe_ops_data():
    """Wipe all ops planning data (daily_assignments, trips, rosters, drivers, buses)."""
    for table in ["daily_assignments", "trips", "rosters", "bus_status_log", "driver_attendance", "drivers", "buses"]:
        run_ops_write(f"DELETE FROM {table}")
    logger.info("Wiped all ops planning data")
    return {"wiped": True}


@router.get("/export/csv")
def export_csv():
    """Export current roster plan as CSV."""
    rosters = run_ops_query("""
        SELECT r.roster_number, r.plan_type, r.ops_days, r.day_category, r.shift,
               r.status, r.roster_type, r.label, r.night_halt AS roster_night_halt,
               r.charging_location AS roster_charging_loc, r.charging_time_mins AS roster_charging_mins,
               r.primary_route, r.effective_from, r.effective_until,
               b.bus_number, b.bus_type, b.operator, b.night_halt AS bus_night_halt,
               d.name AS driver_name, d.mobile AS driver_mobile,
               t.trip_number, t.route_name, t.start_point, t.end_point,
               t.start_time, t.end_time, t.travel_time_mins, t.km_running,
               t.dead_km, t.total_km, t.halt_time_mins, t.total_halt_mins, t.next_available
        FROM rosters r
        LEFT JOIN buses b ON b.id = r.bus_id
        LEFT JOIN drivers d ON d.id = r.driver_id
        LEFT JOIN trips t ON t.roster_id = r.id
        ORDER BY r.roster_number::int, t.trip_number
    """)
    buf = io.StringIO()
    rosters.to_csv(buf, index=False)
    buf.seek(0)
    return StreamingResponse(
        io.BytesIO(buf.getvalue().encode()),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=ops_plan_export.csv"},
    )
