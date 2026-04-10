"""
Import daily ops plan from 'Ops Plan Apr 2026 Onwards.xlsx'.

Each sheet = one date (e.g. '01 Apr (Wed)').
Columns: Roster, Type, Trip, Night Halt, Code, Route Name, Plan (Ops/Non Ops/Buffer/Dead/Maint Non Ops),
         Start Time, End Time, Travel Time, KM Running, Dead KM <> Trip, Total KM, ...

This script:
1. Runs the V4 migration (adds plan_type to trips table)
2. Deletes existing rosters/trips for the target dates
3. Parses each sheet and creates rosters + trips with per-trip plan_type
"""
import os
import re
import sys
import logging
from datetime import date, datetime

import openpyxl

# Add backend to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ops_db import init_ops_db, run_ops_query, run_ops_write

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
logger = logging.getLogger("import-ops-plan")

XLSX_PATH = os.path.join(
    os.path.dirname(__file__), "..", "Ops Plan Apr 2026 Onwards.xlsx"
)

# Column positions (0-indexed) from the Excel structure
COL_SR_NO = 0
COL_ROSTER = 1
COL_TYPE = 2       # Bus type (Switch, JBM, etc.)
COL_TRIP = 3
COL_NIGHT_HALT = 4
COL_CODE = 5
COL_ROUTE_NAME = 6
COL_PLAN = 7       # Ops / Non Ops / Buffer / Dead / Maint Non Ops
COL_START_TIME = 8
COL_END_TIME = 9
COL_TRAVEL_TIME = 10
COL_KM_RUNNING = 11
COL_DEAD_KM = 12
COL_TOTAL_KM = 13
COL_HALT = 14
COL_TOTAL_HALT = 15
COL_NEXT_AVAILABLE = 16
COL_DAY_TIME = 17
COL_DAY_LOCATION = 18
COL_NIGHT_SOC = 19
COL_COUNT = 20
COL_SHIFT = 21
COL_START_POINT = 24
COL_END_POINT = 25
# Weekend section
COL_WEEKEND_ROUTE = 27
COL_SAT_135 = 28
COL_SAT_24 = 29
COL_SUNDAY = 30
# Ops section
COL_OPS_DAYS = 45
COL_OPERATOR = 46
COL_BUS_NO = 47
COL_DRIVER_NAME = 48
COL_DRIVER_MOBILE = 49
COL_SHIFT2 = 50


def _parse_date_from_sheet(name: str) -> date | None:
    """Parse '01 Apr (Wed)' or '03 Apr (Thu) Good Friday' -> date(2026, 4, 1)"""
    m = re.match(r"(\d{1,2})\s+(\w+)", name.strip())
    if not m:
        return None
    day_str, month_str = m.group(1), m.group(2)
    month_map = {
        "Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
        "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12,
    }
    mon = month_map.get(month_str)
    if not mon:
        return None
    return date(2026, mon, int(day_str))


def _cell(ws, row, col):
    """Get cell value (1-indexed row, 0-indexed col)."""
    return ws.cell(row, col + 1).value


def _clean_str(v):
    if v is None:
        return None
    s = str(v).strip()
    return s if s else None


def _parse_float(v):
    if v is None:
        return None
    try:
        return float(v)
    except (ValueError, TypeError):
        return None


def _parse_int(v):
    if v is None:
        return None
    try:
        return int(float(v))
    except (ValueError, TypeError):
        return None


def _parse_time(v):
    """Parse time value to 'HH:MM' string."""
    if v is None:
        return None
    if isinstance(v, datetime):
        return v.strftime("%H:%M")
    if isinstance(v, str):
        v = v.strip()
        if re.match(r"^\d{1,2}:\d{2}", v):
            return v[:5]
    return _clean_str(v)


def _parse_mins(v):
    """Parse minutes from various formats."""
    if v is None:
        return None
    try:
        return int(float(v))
    except (ValueError, TypeError):
        pass
    s = str(v).strip()
    m = re.search(r"(\d+)", s)
    return int(m.group(1)) if m else None


def import_xlsx():
    logger.info("Loading %s", XLSX_PATH)
    wb = openpyxl.load_workbook(XLSX_PATH, data_only=True)

    # Run migration first
    init_ops_db()

    total_rosters = 0
    total_trips = 0

    for sheet_name in wb.sheetnames:
        plan_date = _parse_date_from_sheet(sheet_name)
        if not plan_date:
            logger.warning("Skipping sheet '%s' (can't parse date)", sheet_name)
            continue

        ws = wb[sheet_name]
        logger.info("Processing sheet '%s' -> %s (%d rows)", sheet_name, plan_date, ws.max_row)

        # Delete existing rosters for this date
        existing = run_ops_query(
            "SELECT id FROM rosters WHERE plan_date = %s", (plan_date.isoformat(),)
        )
        if not existing.empty:
            roster_ids = existing["id"].tolist()
            logger.info("  Deleting %d existing rosters for %s", len(roster_ids), plan_date)
            for rid in roster_ids:
                run_ops_write("DELETE FROM trips WHERE roster_id = %s", (rid,))
                run_ops_write("DELETE FROM rosters WHERE id = %s", (rid,))

        # Parse rows grouped by roster number
        # Rows: 1=header, 2+ = data
        current_roster = None
        roster_trips = []
        roster_meta = {}

        def _flush_roster():
            nonlocal total_rosters, total_trips
            if not current_roster or not roster_trips:
                return

            meta = roster_meta
            # Determine roster-level plan_type from majority of trips
            plan_types = [t["plan_type"] for t in roster_trips if t.get("plan_type")]
            roster_plan = plan_types[0] if plan_types else "Ops"

            # Weekend availability
            sat135 = bool(meta.get("sat_135"))
            sat24 = bool(meta.get("sat_24"))
            sunday = bool(meta.get("sunday"))

            roster_id = run_ops_write(
                """INSERT INTO rosters (roster_number, plan_type, bus_id, driver_id, ops_days,
                   plan_date, day_category, shift, status, roster_type, label, night_halt,
                   charging_location, charging_time_mins, charging_window,
                   effective_from, effective_until, primary_route, notes,
                   runs_sat_135, runs_sat_24, runs_sunday, sat_135_plan, sat_24_plan, sunday_plan)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, %s, %s) RETURNING id""",
                (
                    str(current_roster), roster_plan,
                    meta.get("bus_id"), meta.get("driver_id"),
                    meta.get("ops_days"), plan_date.isoformat(),
                    plan_date.strftime("%A"), meta.get("shift"),
                    "active", "weekday",
                    f"{roster_trips[0].get('route_name', '')} R{current_roster}",
                    meta.get("night_halt"),
                    None, None, None,  # charging
                    plan_date.isoformat(), plan_date.isoformat(),  # effective_from/until = exact date
                    roster_trips[0].get("route_name"),
                    None,  # notes
                    sat135, sat24, sunday,
                    meta.get("sat_135_plan"), meta.get("sat_24_plan"), meta.get("sunday_plan"),
                ),
            )
            total_rosters += 1

            for seq, trip in enumerate(roster_trips, 1):
                run_ops_write(
                    """INSERT INTO trips (roster_id, trip_number, route_name, plan_type,
                       start_point, end_point, start_time, end_time,
                       travel_time_mins, km_running, dead_km, total_km,
                       halt_time_mins, total_halt_mins, next_available, sequence)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING id""",
                    (
                        roster_id, trip["trip_number"], trip["route_name"], trip["plan_type"],
                        trip.get("start_point"), trip.get("end_point"),
                        trip.get("start_time"), trip.get("end_time"),
                        trip.get("travel_time"), trip.get("km_running"),
                        trip.get("dead_km"), trip.get("total_km"),
                        trip.get("halt"), trip.get("total_halt"),
                        trip.get("next_available"), seq,
                    ),
                )
                total_trips += 1

        for row_num in range(2, ws.max_row + 1):
            roster_num = _cell(ws, row_num, COL_ROSTER)
            trip_num = _cell(ws, row_num, COL_TRIP)

            if roster_num is None and trip_num is None:
                continue

            # If new roster number, flush previous
            if roster_num is not None:
                try:
                    roster_int = int(float(roster_num))
                except (ValueError, TypeError):
                    continue

                if roster_int != current_roster:
                    _flush_roster()
                    current_roster = roster_int
                    roster_trips = []
                    roster_meta = {
                        "bus_type": _clean_str(_cell(ws, row_num, COL_TYPE)),
                        "night_halt": _clean_str(_cell(ws, row_num, COL_NIGHT_HALT)),
                        "shift": _clean_str(_cell(ws, row_num, COL_SHIFT2)),
                        "ops_days": _parse_int(_cell(ws, row_num, COL_OPS_DAYS)),
                        "sat_135": _clean_str(_cell(ws, row_num, COL_SAT_135)),
                        "sat_24": _clean_str(_cell(ws, row_num, COL_SAT_24)),
                        "sunday": _clean_str(_cell(ws, row_num, COL_SUNDAY)),
                        "sat_135_plan": _clean_str(_cell(ws, row_num, COL_SAT_135)),
                        "sat_24_plan": _clean_str(_cell(ws, row_num, COL_SAT_24)),
                        "sunday_plan": _clean_str(_cell(ws, row_num, COL_SUNDAY)),
                    }
                    # Bus/driver lookup
                    bus_num = _clean_str(_cell(ws, row_num, COL_BUS_NO))
                    driver_name = _clean_str(_cell(ws, row_num, COL_DRIVER_NAME))
                    roster_meta["bus_id"] = _lookup_bus(bus_num) if bus_num else None
                    roster_meta["driver_id"] = _lookup_driver(driver_name) if driver_name else None

            if trip_num is None:
                continue

            try:
                trip_num_int = int(float(trip_num))
            except (ValueError, TypeError):
                continue

            trip_data = {
                "trip_number": str(trip_num_int),
                "route_name": _clean_str(_cell(ws, row_num, COL_ROUTE_NAME)),
                "plan_type": _clean_str(_cell(ws, row_num, COL_PLAN)) or "Ops",
                "start_time": _parse_time(_cell(ws, row_num, COL_START_TIME)),
                "end_time": _parse_time(_cell(ws, row_num, COL_END_TIME)),
                "travel_time": _parse_mins(_cell(ws, row_num, COL_TRAVEL_TIME)),
                "km_running": _parse_float(_cell(ws, row_num, COL_KM_RUNNING)),
                "dead_km": _parse_float(_cell(ws, row_num, COL_DEAD_KM)),
                "total_km": _parse_float(_cell(ws, row_num, COL_TOTAL_KM)),
                "halt": _parse_mins(_cell(ws, row_num, COL_HALT)),
                "total_halt": _parse_mins(_cell(ws, row_num, COL_TOTAL_HALT)),
                "next_available": _parse_time(_cell(ws, row_num, COL_NEXT_AVAILABLE)),
                "start_point": _clean_str(_cell(ws, row_num, COL_START_POINT)),
                "end_point": _clean_str(_cell(ws, row_num, COL_END_POINT)),
            }
            roster_trips.append(trip_data)

        # Flush last roster
        _flush_roster()

    logger.info("Import complete: %d rosters, %d trips", total_rosters, total_trips)
    return total_rosters, total_trips


# ── Bus/Driver lookup caches ──
_bus_cache = {}
_driver_cache = {}


def _lookup_bus(bus_number: str) -> int | None:
    if bus_number in _bus_cache:
        return _bus_cache[bus_number]
    df = run_ops_query("SELECT id FROM buses WHERE bus_number = %s", (bus_number,))
    bus_id = int(df.iloc[0]["id"]) if not df.empty else None
    _bus_cache[bus_number] = bus_id
    return bus_id


def _lookup_driver(name: str) -> int | None:
    if name in _driver_cache:
        return _driver_cache[name]
    df = run_ops_query("SELECT id FROM drivers WHERE name = %s", (name,))
    driver_id = int(df.iloc[0]["id"]) if not df.empty else None
    _driver_cache[name] = driver_id
    return driver_id


if __name__ == "__main__":
    import_xlsx()
