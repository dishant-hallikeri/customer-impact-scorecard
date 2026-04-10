# ── Buses ──

LIST_BUSES = """
SELECT id, bus_number, bus_type, operator, night_halt,
       charging_station, parking_station, status,
       night_soc, charging_location, charging_time_mins, updated_at
FROM buses ORDER BY bus_number
"""

BUS_DASHBOARD = """
SELECT
    COUNT(*) AS total,
    COUNT(*) FILTER (WHERE status = 'Ops') AS ops,
    COUNT(*) FILTER (WHERE status = 'Maintenance') AS maintenance,
    COUNT(*) FILTER (WHERE status = 'Breakdown') AS breakdown,
    COUNT(*) FILTER (WHERE status = 'Held Up') AS held_up
FROM buses
"""

BUS_BY_TYPE = """
SELECT bus_type, COUNT(*) AS count FROM buses GROUP BY bus_type ORDER BY count DESC
"""

BUS_BY_OPERATOR = """
SELECT operator, COUNT(*) AS count FROM buses GROUP BY operator ORDER BY count DESC
"""

BUS_HISTORY = """
SELECT id, date, status, notes, created_at
FROM bus_status_log WHERE bus_id = %s
ORDER BY created_at DESC LIMIT 50
"""

INSERT_BUS = """
INSERT INTO buses (bus_number, bus_type, operator, night_halt, charging_station,
                   parking_station, status, night_soc, charging_location, charging_time_mins)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
RETURNING id
"""

UPDATE_BUS = """
UPDATE buses SET bus_number=%s, bus_type=%s, operator=%s, night_halt=%s,
       charging_station=%s, parking_station=%s, status=%s, night_soc=%s,
       charging_location=%s, charging_time_mins=%s, updated_at=CURRENT_TIMESTAMP
WHERE id=%s
"""

DELETE_BUS = "DELETE FROM buses WHERE id = %s"

INSERT_BUS_STATUS_LOG = """
INSERT INTO bus_status_log (bus_id, date, status, notes) VALUES (%s, CURRENT_DATE, %s, %s)
"""

# ── Drivers ──

LIST_DRIVERS = """
SELECT id, name, mobile, COALESCE(status, 'active') AS status, created_at, updated_at FROM drivers ORDER BY name
"""

INSERT_DRIVER = """
INSERT INTO drivers (name, mobile) VALUES (%s, %s) RETURNING id
"""

UPDATE_DRIVER = """
UPDATE drivers SET name=%s, mobile=%s, updated_at=CURRENT_TIMESTAMP WHERE id=%s
"""

UPDATE_DRIVER_STATUS = """
UPDATE drivers SET status=%s, updated_at=CURRENT_TIMESTAMP WHERE id=%s
"""

DELETE_DRIVER = "DELETE FROM drivers WHERE id = %s"

# ── Attendance ──

LIST_ATTENDANCE = """
SELECT da.id, da.date, da.shift, da.status, da.steering_duty, da.driver_seq,
       da.roster_id, da.driver_id, d.name AS driver_name, d.mobile AS driver_mobile
FROM driver_attendance da
JOIN drivers d ON d.id = da.driver_id
WHERE da.date = %s
ORDER BY d.name
"""

ATTENDANCE_SUMMARY = """
SELECT
    date,
    COUNT(*) AS total,
    COUNT(*) FILTER (WHERE status = 'Present') AS present,
    COUNT(*) FILTER (WHERE status = 'Absent') AS absent,
    COUNT(*) FILTER (WHERE status = 'Leave') AS on_leave
FROM driver_attendance
WHERE date BETWEEN %s AND %s
GROUP BY date ORDER BY date
"""

INSERT_ATTENDANCE = """
INSERT INTO driver_attendance (driver_id, date, shift, status, steering_duty, driver_seq, roster_id)
VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id
"""

UPDATE_ATTENDANCE = """
UPDATE driver_attendance SET shift=%s, status=%s, steering_duty=%s, driver_seq=%s, roster_id=%s
WHERE id=%s
"""

# ── Rosters ──

LIST_ROSTERS = """
SELECT r.id, r.roster_number, r.plan_type, r.ops_days, r.plan_date, r.day_category, r.shift,
       r.status, r.roster_type, r.label, r.night_halt, r.charging_location,
       r.charging_time_mins, r.charging_window, r.effective_from, r.effective_until,
       r.primary_route, r.notes,
       r.bus_id, b.bus_number, b.bus_type, b.operator, b.status AS bus_status,
       r.driver_id, d.name AS driver_name, d.mobile AS driver_mobile
FROM rosters r
LEFT JOIN buses b ON b.id = r.bus_id
LEFT JOIN drivers d ON d.id = r.driver_id
WHERE 1=1
"""

ROSTER_BY_ID = """
SELECT r.id, r.roster_number, r.plan_type, r.ops_days, r.plan_date, r.day_category, r.shift,
       r.status, r.roster_type, r.label, r.night_halt, r.charging_location,
       r.charging_time_mins, r.charging_window, r.effective_from, r.effective_until,
       r.primary_route, r.notes,
       r.bus_id, b.bus_number, b.bus_type, b.operator,
       r.driver_id, d.name AS driver_name, d.mobile AS driver_mobile
FROM rosters r
LEFT JOIN buses b ON b.id = r.bus_id
LEFT JOIN drivers d ON d.id = r.driver_id
WHERE r.id = %s
"""

ROSTER_TRIPS = """
SELECT id, trip_number, route_name, plan_type, start_point, end_point,
       start_time, end_time, travel_time_mins, km_running, dead_km, total_km,
       halt_time_mins, total_halt_mins, next_available, sequence
FROM trips WHERE roster_id = %s
ORDER BY COALESCE(sequence, trip_number::int)
"""

INSERT_ROSTER = """
INSERT INTO rosters (roster_number, plan_type, bus_id, driver_id, ops_days, plan_date,
                     day_category, shift, status, roster_type, label, night_halt,
                     charging_location, charging_time_mins, charging_window,
                     effective_from, effective_until, primary_route, notes,
                     runs_sat_135, runs_sat_24, runs_sunday,
                     sat_135_plan, sat_24_plan, sunday_plan)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
        %s, %s, %s, %s, %s, %s)
RETURNING id
"""

UPDATE_ROSTER = """
UPDATE rosters SET roster_number=%s, plan_type=%s, bus_id=%s, driver_id=%s,
       ops_days=%s, plan_date=%s, day_category=%s, shift=%s,
       status=%s, roster_type=%s, label=%s, night_halt=%s,
       charging_location=%s, charging_time_mins=%s, charging_window=%s,
       effective_from=%s, effective_until=%s, primary_route=%s, notes=%s,
       updated_at=CURRENT_TIMESTAMP
WHERE id=%s
"""

DELETE_ROSTER = "DELETE FROM rosters WHERE id = %s"

INSERT_TRIP = """
INSERT INTO trips (roster_id, trip_number, route_name, plan_type, start_point, end_point,
                   start_time, end_time, travel_time_mins, km_running, dead_km, total_km,
                   halt_time_mins, total_halt_mins, next_available, sequence)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id
"""

UPDATE_TRIP = """
UPDATE trips SET trip_number=%s, route_name=%s, plan_type=%s, start_point=%s, end_point=%s,
       start_time=%s, end_time=%s, travel_time_mins=%s, km_running=%s, dead_km=%s, total_km=%s,
       halt_time_mins=%s, total_halt_mins=%s, next_available=%s, sequence=%s
WHERE id=%s
"""

DELETE_TRIP = "DELETE FROM trips WHERE id = %s"

ROSTER_SUMMARY = """
SELECT
    COUNT(DISTINCT r.id) AS total_rosters,
    COUNT(DISTINCT r.bus_id) AS buses_assigned,
    COUNT(DISTINCT r.driver_id) AS drivers_assigned,
    COALESCE(SUM(t.total_km), 0) AS total_km,
    COALESCE(SUM(t.km_running), 0) AS running_km,
    COALESCE(SUM(t.dead_km), 0) AS dead_km,
    COUNT(t.id) AS total_trips,
    COUNT(DISTINCT r.id) FILTER (WHERE r.status = 'active') AS active_rosters,
    COUNT(DISTINCT r.id) FILTER (WHERE r.status = 'draft') AS draft_rosters,
    COUNT(DISTINCT r.id) FILTER (WHERE r.status = 'archived') AS archived_rosters
FROM rosters r
LEFT JOIN trips t ON t.roster_id = r.id
WHERE 1=1
"""

# ── Roster Lifecycle ──

ACTIVATE_ROSTER = "UPDATE rosters SET status = 'active', updated_at = CURRENT_TIMESTAMP WHERE id = %s"
ARCHIVE_ROSTER = "UPDATE rosters SET status = 'archived', updated_at = CURRENT_TIMESTAMP WHERE id = %s"

CLONE_ROSTER = """
INSERT INTO rosters (roster_number, plan_type, bus_id, driver_id, ops_days, plan_date,
                     day_category, shift, status, roster_type, label, night_halt,
                     charging_location, charging_time_mins, charging_window,
                     effective_from, effective_until, primary_route, notes)
SELECT roster_number || ' (copy)', plan_type, bus_id, driver_id, ops_days, plan_date,
       day_category, shift, 'draft', roster_type, COALESCE(label, '') || ' (copy)', night_halt,
       charging_location, charging_time_mins, charging_window,
       effective_from, effective_until, primary_route, notes
FROM rosters WHERE id = %s
RETURNING id
"""

CLONE_TRIPS = """
INSERT INTO trips (roster_id, trip_number, route_name, plan_type, start_point, end_point,
                   start_time, end_time, travel_time_mins, km_running, dead_km, total_km,
                   halt_time_mins, total_halt_mins, next_available, sequence)
SELECT %s, trip_number, route_name, plan_type, start_point, end_point,
       start_time, end_time, travel_time_mins, km_running, dead_km, total_km,
       halt_time_mins, total_halt_mins, next_available, sequence
FROM trips WHERE roster_id = %s
"""

# ── Roster Metrics ──

ROSTER_METRICS = """
SELECT
    COALESCE(SUM(t.total_km), 0) AS total_km,
    COALESCE(SUM(t.km_running), 0) AS running_km,
    COALESCE(SUM(t.dead_km), 0) AS dead_km,
    CASE WHEN SUM(t.total_km) > 0 THEN ROUND(SUM(t.dead_km) * 100.0 / SUM(t.total_km), 1) ELSE 0 END AS dead_km_pct,
    COUNT(t.id) AS trip_count,
    MIN(t.start_time) AS first_start,
    MAX(t.end_time) AS last_end,
    STRING_AGG(DISTINCT t.route_name, ', ' ORDER BY t.route_name) AS routes_served
FROM trips t
WHERE t.roster_id = %s
"""

# ── Route Breakdown ──

ROUTE_BREAKDOWN = """
SELECT
    t.route_name,
    COUNT(DISTINCT r.id) AS roster_count,
    COUNT(DISTINCT r.bus_id) AS bus_count,
    COUNT(t.id) AS total_trips,
    COALESCE(SUM(t.total_km), 0) AS total_km,
    COALESCE(SUM(t.km_running), 0) AS running_km,
    COALESCE(SUM(t.dead_km), 0) AS dead_km
FROM trips t
JOIN rosters r ON r.id = t.roster_id
WHERE t.route_name IS NOT NULL
GROUP BY t.route_name
ORDER BY t.route_name
"""

ROUTE_ROSTERS = """
SELECT r.id, r.roster_number, r.status, r.roster_type, r.label,
       b.bus_number, b.bus_type, d.name AS driver_name,
       COUNT(t.id) AS trip_count,
       COALESCE(SUM(t.total_km), 0) AS total_km,
       MIN(t.start_time) AS first_start,
       MAX(t.end_time) AS last_end
FROM rosters r
JOIN trips t ON t.roster_id = r.id
LEFT JOIN buses b ON b.id = r.bus_id
LEFT JOIN drivers d ON d.id = r.driver_id
WHERE t.route_name = %s
GROUP BY r.id, r.roster_number, r.status, r.roster_type, r.label,
         b.bus_number, b.bus_type, d.name
ORDER BY r.roster_number
"""

# ── Master Sheet / Daily Assignments ──

MASTER_SHEET = """
SELECT da.id, da.date, da.source, da.notes AS assignment_notes,
       r.id AS roster_id, r.roster_number, r.plan_type, r.roster_type,
       r.status AS roster_status, r.label, r.night_halt, r.primary_route,
       r.shift, r.charging_location, r.charging_time_mins, r.charging_window,
       r.ops_days, r.notes AS roster_notes,
       da.bus_id, b.bus_number, b.bus_type, b.operator, b.status AS bus_status,
       da.driver_id, d.name AS driver_name, d.mobile AS driver_mobile
FROM daily_assignments da
JOIN rosters r ON r.id = da.roster_id
LEFT JOIN buses b ON b.id = da.bus_id
LEFT JOIN drivers d ON d.id = da.driver_id
WHERE da.date = %s
ORDER BY r.roster_number::int
"""

INSERT_DAILY_ASSIGNMENT = """
INSERT INTO daily_assignments (date, roster_id, bus_id, driver_id, source, notes)
VALUES (%s, %s, %s, %s, %s, %s)
ON CONFLICT (date, roster_id) DO UPDATE SET
    bus_id = EXCLUDED.bus_id,
    driver_id = EXCLUDED.driver_id,
    source = EXCLUDED.source,
    notes = EXCLUDED.notes
RETURNING id
"""

UPDATE_DAILY_ASSIGNMENT = """
UPDATE daily_assignments SET bus_id=%s, driver_id=%s, source='manual', notes=%s
WHERE id=%s
"""

MASTER_SHEET_SUMMARY = """
SELECT
    COUNT(*) AS total_assignments,
    COUNT(DISTINCT da.bus_id) AS buses_deployed,
    COUNT(DISTINCT da.driver_id) AS drivers_assigned,
    COUNT(*) FILTER (WHERE b.status IN ('Maintenance', 'Breakdown')) AS buses_unavailable,
    COUNT(*) FILTER (WHERE da.driver_id IS NULL) AS unassigned_drivers
FROM daily_assignments da
LEFT JOIN buses b ON b.id = da.bus_id
WHERE da.date = %s
"""
