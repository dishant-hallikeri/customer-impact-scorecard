"""
Historical Ops Plan Import — ingests daily xlsx sheets into historical_daily_plan table.

Each sheet tab = one date. Rows = trips grouped by roster number.
Column mapping from xlsx headers to DB fields.
"""
import io
import re
import logging
from datetime import datetime
from typing import Optional

import openpyxl
import pandas as pd
from fastapi import APIRouter, UploadFile, File, Query, HTTPException

from ops_db import run_ops_query, run_ops_write, run_ops_write_many, get_ops_connection, _sanitize_for_json

router = APIRouter(prefix="/api/ops-plan/historical", tags=["historical-import"])
logger = logging.getLogger("historical-import")


# ── Column mapping: xlsx header → db field ──

WEEKDAY_COL_MAP = {
    "Sr. No": "sr_no",
    "Roster No.": "roster_number",
    "Type": "bus_type",
    "Trip": "trip_number",
    "Night Halt": "night_halt",
    "Code": "trip_code",
    "New Route Name": "route_name",
    "Weekday Plan": "plan_type",
    "New Weekday Trip Time": "start_time",
    "Weekday Trip End Time": "end_time",
    "Start Point": "start_point",
    "End Point": "end_point",
}

# Columns at fixed positions (to handle duplicate names for weekend section)
POS_MAP = {
    11: "travel_time",        # Travel Time (weekday)
    12: "km_running",         # KM Running (weekday)
    13: "dead_km",            # Dead KM Before Trip (weekday)
    14: "total_km",           # Total Est. KM (weekday)
    15: "halt_mins",          # Halt (weekday)
    16: "total_halt_mins",    # Total Halt (weekday)
    17: "next_available",     # Next Available Slot (weekday)
    18: "charging_time",      # Charging Time Including Travel Time
    19: "charging_location",  # Charging Location (weekday)
    20: "driver_duty_hours",  # Driver Duty Hours (weekday)
    25: "weekend_route",      # Weekend Route Name
    26: "sat_135_plan",       # 1/3/5 Sat
    27: "sat_24_plan",        # 2/4 Sat
    28: "sunday_plan",        # Every Sundays
    43: "ops_days",           # Ops Days
    44: "operator",           # Operator
    45: "bus_number",         # Bus No.
    46: "driver_name",        # Driver Name
    47: "driver_mobile",      # Driver Mob No.
    48: "shift",              # Shift
    49: "bus_handover_location",  # Bus Handover Location
    50: "shift_end",          # Shift End
    51: "shift_end_location", # Shift End Location
    52: "remarks",            # Remarks
    53: "primary_route_tag",  # Primary Route Tag
    55: "swapped_buses",      # Swapped Buses
}


INSERT_HISTORICAL = """
INSERT INTO historical_daily_plan (
    plan_date, day_name, roster_number, bus_type, trip_number, trip_code,
    night_halt, route_name, plan_type, start_time, end_time,
    travel_time_mins, km_running, dead_km, total_km,
    halt_mins, total_halt_mins, next_available,
    charging_time, charging_location, driver_duty_hours,
    start_point, end_point,
    weekend_route, sat_135_plan, sat_24_plan, sunday_plan,
    ops_days, operator, bus_number, driver_name, driver_mobile,
    shift, bus_handover_location, shift_end, shift_end_location,
    remarks, primary_route_tag, swapped_buses, source_sheet
) VALUES (
    %s, %s, %s, %s, %s, %s,
    %s, %s, %s, %s, %s,
    %s, %s, %s, %s,
    %s, %s, %s,
    %s, %s, %s,
    %s, %s,
    %s, %s, %s, %s,
    %s, %s, %s, %s, %s,
    %s, %s, %s, %s,
    %s, %s, %s, %s
)
"""


def _parse_date_from_sheet_name(name: str) -> tuple:
    """Parse date from sheet names like '03 Feb (Tue)', '19 Mar (Thu) - Gudi Padwa'.
    Returns (date, day_name) or (None, None) if not a date sheet.
    """
    m = re.match(r"(\d{1,2})\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\((\w+)\)", name)
    if not m:
        return None, None
    day, month_str, day_name = m.groups()
    # Detect year from context — these sheets are Feb-Mar, likely 2025 or 2026
    # We'll default to 2026 but allow override
    month_map = {"Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
                 "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12}
    month = month_map.get(month_str)
    if not month:
        return None, None
    return (int(day), month, day_name), name


def _parse_mins(val) -> Optional[int]:
    """Extract integer minutes from strings like '101 Mins', '20', etc."""
    if val is None:
        return None
    s = str(val).strip()
    if not s:
        return None
    m = re.search(r"(\d+)", s)
    return int(m.group(1)) if m else None


def _parse_km(val) -> Optional[float]:
    """Extract km value from strings like '50 KM', '4.5', etc."""
    if val is None:
        return None
    s = str(val).strip()
    if not s:
        return None
    m = re.search(r"([\d.]+)", s)
    return float(m.group(1)) if m else None


def _parse_int(val) -> Optional[int]:
    """Parse integer, handling floats like 1.0 from Excel. Caps at PostgreSQL int max."""
    if val is None:
        return None
    try:
        v = int(float(val))
        # PostgreSQL INTEGER range: -2147483648 to 2147483647
        if v > 2147483647 or v < -2147483648:
            return None
        return v
    except (ValueError, TypeError):
        return None


def _clean_str(val) -> Optional[str]:
    """Convert cell value to clean string or None."""
    if val is None:
        return None
    s = str(val).strip()
    return s if s and s.lower() not in ("none", "nan") else None


def _format_time(val) -> Optional[str]:
    """Format time values — handles datetime objects from Excel and strings."""
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.strftime("%H:%M")
    s = str(val).strip()
    return s if s and s.lower() not in ("none", "nan") else None


def _parse_sheet(ws, plan_date, day_name, sheet_name, year=2026):
    """Parse a single worksheet into a list of parameter tuples for INSERT."""
    from datetime import date as date_type
    d = date_type(year, plan_date[1], plan_date[0])

    rows_data = []
    for row_idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
        if not row or len(row) < 10:
            continue

        # Skip empty rows — check if roster number exists
        roster_raw = row[1]  # Column B = Roster No. (0-indexed: col 2 → index 1)
        if roster_raw is None:
            continue

        roster_num = _clean_str(roster_raw)
        if not roster_num:
            continue

        # Try to normalize roster number (remove .0 from floats)
        try:
            roster_num = str(int(float(roster_num)))
        except (ValueError, TypeError):
            pass

        # Extract named columns by position (0-indexed)
        def cell(idx):
            return row[idx] if idx < len(row) else None

        trip_num = _parse_int(cell(3))        # Trip
        trip_code = _clean_str(cell(5))        # Code
        bus_type = _clean_str(cell(2))         # Type
        night_halt = _clean_str(cell(4))       # Night Halt
        route_name = _clean_str(cell(6))       # New Route Name
        plan_type = _clean_str(cell(7))        # Weekday Plan
        start_time = _format_time(cell(8))     # New Weekday Trip Time
        end_time = _format_time(cell(9))       # Weekday Trip End Time
        travel_time = _parse_mins(cell(10))    # Travel Time
        km_running = _parse_km(cell(11))       # KM Running
        dead_km = _parse_km(cell(12))          # Dead KM Before Trip
        total_km = _parse_km(cell(13))         # Total Est. KM
        halt_mins = _parse_mins(cell(14))      # Halt
        total_halt = _parse_mins(cell(15))     # Total Halt
        next_avail = _clean_str(cell(16))      # Next Available Slot
        charging_time = _clean_str(cell(17))   # Charging Time
        charging_loc = _clean_str(cell(18))    # Charging Location
        duty_hours = _clean_str(cell(19))      # Driver Duty Hours
        start_point = _clean_str(cell(21))     # Start Point
        end_point = _clean_str(cell(22))       # End Point
        weekend_route = _clean_str(cell(24))   # Weekend Route Name
        sat_135 = _clean_str(cell(25))         # 1/3/5 Sat
        sat_24 = _clean_str(cell(26))          # 2/4 Sat
        sunday = _clean_str(cell(27))          # Every Sundays
        ops_days = _parse_int(cell(42))        # Ops Days
        operator = _clean_str(cell(43))        # Operator
        bus_number = _clean_str(cell(44))      # Bus No.
        driver_name = _clean_str(cell(45))     # Driver Name
        driver_mobile = _clean_str(cell(46))   # Driver Mob No.
        shift = _clean_str(cell(47))           # Shift
        handover_loc = _clean_str(cell(48))    # Bus Handover Location
        shift_end = _clean_str(cell(49))       # Shift End
        shift_end_loc = _clean_str(cell(50))   # Shift End Location
        remarks = _clean_str(cell(51))         # Remarks
        route_tag = _clean_str(cell(52))       # Primary Route Tag
        swapped = _clean_str(cell(54))         # Swapped Buses

        rows_data.append((
            d, day_name, roster_num, bus_type, trip_num, trip_code,
            night_halt, route_name, plan_type, start_time, end_time,
            travel_time, km_running, dead_km, total_km,
            halt_mins, total_halt, next_avail,
            charging_time, charging_loc, duty_hours,
            start_point, end_point,
            weekend_route, sat_135, sat_24, sunday,
            ops_days, operator, bus_number, driver_name, driver_mobile,
            shift, handover_loc, shift_end, shift_end_loc,
            remarks, route_tag, swapped, sheet_name,
        ))

    return rows_data


@router.post("/import")
async def import_historical_xlsx(
    file: UploadFile = File(...),
    year: int = Query(2026, description="Year for the dates in sheet tabs"),
):
    """Import historical ops plan xlsx. Each sheet tab = one day's plan."""
    content = await file.read()
    if len(content) > 100 * 1024 * 1024:  # 100MB limit for historical files
        raise HTTPException(status_code=400, detail="File too large. Maximum 100MB.")

    logger.info("Historical import: reading xlsx (%d bytes)", len(content))

    wb = openpyxl.load_workbook(io.BytesIO(content), data_only=True, read_only=True)

    date_sheets = []
    skipped_sheets = []

    for name in wb.sheetnames:
        parsed, sheet_name = _parse_date_from_sheet_name(name)
        if parsed:
            date_sheets.append((name, parsed, sheet_name))
        else:
            skipped_sheets.append(name)

    if not date_sheets:
        raise HTTPException(status_code=400, detail="No date sheets found. Expected tabs like '03 Feb (Tue)'.")

    logger.info("Found %d date sheets, skipping: %s", len(date_sheets), skipped_sheets)

    total_rows = 0
    sheets_imported = 0
    errors = []

    for sheet_name, parsed_date, source_name in date_sheets:
        ws = wb[sheet_name]
        try:
            rows = _parse_sheet(ws, parsed_date, parsed_date[2], source_name, year)
            if rows:
                # Delete existing data for this date before inserting
                from datetime import date as date_type
                d = date_type(year, parsed_date[1], parsed_date[0])
                run_ops_write("DELETE FROM historical_daily_plan WHERE plan_date = %s", (d,))
                run_ops_write_many(INSERT_HISTORICAL, rows)
                total_rows += len(rows)
                sheets_imported += 1
                logger.info("Imported %s: %d rows", sheet_name, len(rows))
        except Exception as e:
            logger.error("Failed to import sheet %s: %s", sheet_name, e)
            errors.append({"sheet": sheet_name, "error": str(e)})

    wb.close()

    return {
        "imported": True,
        "sheets_imported": sheets_imported,
        "sheets_skipped": skipped_sheets,
        "total_rows": total_rows,
        "errors": errors if errors else None,
        "year": year,
    }


@router.get("/dates")
def list_historical_dates():
    """List all dates with historical data and their roster/trip counts."""
    df = run_ops_query("""
        SELECT plan_date, day_name,
               COUNT(DISTINCT roster_number) AS roster_count,
               COUNT(*) AS trip_count,
               COUNT(DISTINCT bus_number) FILTER (WHERE bus_number IS NOT NULL) AS bus_count,
               COUNT(DISTINCT driver_name) FILTER (WHERE driver_name IS NOT NULL) AS driver_count,
               source_sheet
        FROM historical_daily_plan
        GROUP BY plan_date, day_name, source_sheet
        ORDER BY plan_date
    """)
    return {"dates": _sanitize_for_json(df.to_dict(orient="records")) if not df.empty else []}


@router.get("/plan")
def get_historical_plan(
    target_date: str = Query(...),
    roster_number: Optional[str] = None,
):
    """Get historical plan for a specific date, optionally filtered by roster."""
    sql = """
        SELECT * FROM historical_daily_plan
        WHERE plan_date = %s
    """
    params = [target_date]
    if roster_number:
        sql += " AND roster_number = %s"
        params.append(roster_number)
    sql += " ORDER BY roster_number::int, trip_number"

    df = run_ops_query(sql, tuple(params))
    if df.empty:
        return {"date": target_date, "rosters": [], "summary": {}}

    records = _sanitize_for_json(df.to_dict(orient="records"))

    # Group by roster for structured response
    rosters = {}
    for r in records:
        rn = r["roster_number"]
        if rn not in rosters:
            rosters[rn] = {
                "roster_number": rn,
                "bus_type": r.get("bus_type"),
                "bus_number": r.get("bus_number"),
                "driver_name": r.get("driver_name"),
                "driver_mobile": r.get("driver_mobile"),
                "operator": r.get("operator"),
                "shift": r.get("shift"),
                "night_halt": r.get("night_halt"),
                "plan_type": r.get("plan_type"),
                "ops_days": r.get("ops_days"),
                "primary_route_tag": r.get("primary_route_tag"),
                "bus_handover_location": r.get("bus_handover_location"),
                "trips": [],
            }
        rosters[rn]["trips"].append(r)

    roster_list = sorted(rosters.values(), key=lambda x: int(x["roster_number"]) if x["roster_number"].isdigit() else 0)

    # Summary
    total_km = sum(r.get("total_km") or 0 for r in records)
    dead_km = sum(r.get("dead_km") or 0 for r in records)
    summary = {
        "total_rosters": len(rosters),
        "total_trips": len(records),
        "buses_deployed": len(set(r.get("bus_number") for r in records if r.get("bus_number"))),
        "drivers_assigned": len(set(r.get("driver_name") for r in records if r.get("driver_name"))),
        "total_km": round(total_km, 1),
        "dead_km": round(dead_km, 1),
        "dead_km_pct": round(dead_km * 100 / total_km, 1) if total_km > 0 else 0,
    }

    return {
        "date": target_date,
        "day_name": records[0].get("day_name") if records else None,
        "rosters": roster_list,
        "summary": summary,
    }


@router.get("/roster-tracker")
def roster_tracker(
    roster_number: str = Query(...),
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
):
    """Track a single roster across all historical dates — see bus/driver changes over time."""
    sql = """
        SELECT plan_date, day_name, bus_number, driver_name, operator, shift, plan_type,
               COUNT(*) AS trip_count,
               COALESCE(SUM(total_km), 0) AS total_km,
               COALESCE(SUM(dead_km), 0) AS dead_km,
               COALESCE(SUM(km_running), 0) AS running_km,
               MIN(start_time) AS first_trip,
               MAX(end_time) AS last_trip,
               STRING_AGG(DISTINCT route_name, ', ' ORDER BY route_name) AS routes
        FROM historical_daily_plan
        WHERE roster_number = %s
    """
    params = [roster_number]
    if start_date:
        sql += " AND plan_date >= %s"
        params.append(start_date)
    if end_date:
        sql += " AND plan_date <= %s"
        params.append(end_date)
    sql += " GROUP BY plan_date, day_name, bus_number, driver_name, operator, shift, plan_type ORDER BY plan_date"

    df = run_ops_query(sql, tuple(params))
    return {"roster_number": roster_number, "history": _sanitize_for_json(df.to_dict(orient="records")) if not df.empty else []}


@router.get("/bus-tracker")
def bus_tracker(
    bus_number: str = Query(...),
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
):
    """Track a single bus across all historical dates — see which roster/driver it was assigned to."""
    sql = """
        SELECT plan_date, day_name, roster_number, driver_name, plan_type,
               COUNT(*) AS trip_count,
               COALESCE(SUM(total_km), 0) AS total_km,
               STRING_AGG(DISTINCT route_name, ', ' ORDER BY route_name) AS routes
        FROM historical_daily_plan
        WHERE bus_number = %s
    """
    params = [bus_number]
    if start_date:
        sql += " AND plan_date >= %s"
        params.append(start_date)
    if end_date:
        sql += " AND plan_date <= %s"
        params.append(end_date)
    sql += " GROUP BY plan_date, day_name, roster_number, driver_name, plan_type ORDER BY plan_date"

    df = run_ops_query(sql, tuple(params))
    return {"bus_number": bus_number, "history": _sanitize_for_json(df.to_dict(orient="records")) if not df.empty else []}


@router.get("/summary")
def historical_summary(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
):
    """Aggregate summary across all historical dates."""
    sql = """
        SELECT plan_date, day_name,
               COUNT(DISTINCT roster_number) AS rosters,
               COUNT(*) AS trips,
               COUNT(DISTINCT bus_number) FILTER (WHERE bus_number IS NOT NULL) AS buses,
               COUNT(DISTINCT driver_name) FILTER (WHERE driver_name IS NOT NULL) AS drivers,
               COALESCE(SUM(total_km), 0) AS total_km,
               COALESCE(SUM(dead_km), 0) AS dead_km,
               COUNT(DISTINCT roster_number) FILTER (WHERE plan_type = 'Ops') AS ops_rosters,
               COUNT(DISTINCT roster_number) FILTER (WHERE plan_type = 'Non Ops') AS non_ops_rosters
        FROM historical_daily_plan
        WHERE 1=1
    """
    params = []
    if start_date:
        sql += " AND plan_date >= %s"
        params.append(start_date)
    if end_date:
        sql += " AND plan_date <= %s"
        params.append(end_date)
    sql += " GROUP BY plan_date, day_name ORDER BY plan_date"

    df = run_ops_query(sql, tuple(params) if params else None)
    return {"daily_summary": _sanitize_for_json(df.to_dict(orient="records")) if not df.empty else []}


@router.delete("/clear")
def clear_historical(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
):
    """Clear historical data, optionally for a date range."""
    sql = "DELETE FROM historical_daily_plan WHERE 1=1"
    params = []
    if start_date:
        sql += " AND plan_date >= %s"
        params.append(start_date)
    if end_date:
        sql += " AND plan_date <= %s"
        params.append(end_date)
    count = run_ops_write(sql, tuple(params) if params else None)
    return {"cleared": True, "rows_deleted": count}
