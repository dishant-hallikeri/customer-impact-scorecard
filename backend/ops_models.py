SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS drivers (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    mobile TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS buses (
    id SERIAL PRIMARY KEY,
    bus_number TEXT NOT NULL UNIQUE,
    bus_type TEXT,
    operator TEXT,
    night_halt TEXT,
    charging_station TEXT,
    parking_station TEXT,
    status TEXT DEFAULT 'Ops',
    night_soc REAL,
    charging_location TEXT,
    charging_time_mins INTEGER,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS rosters (
    id SERIAL PRIMARY KEY,
    roster_number TEXT NOT NULL,
    plan_type TEXT,
    bus_id INTEGER REFERENCES buses(id) ON DELETE SET NULL,
    driver_id INTEGER REFERENCES drivers(id) ON DELETE SET NULL,
    ops_days INTEGER,
    plan_date DATE,
    day_category TEXT,
    shift TEXT,
    status TEXT DEFAULT 'active',
    roster_type TEXT DEFAULT 'weekday',
    label TEXT,
    night_halt TEXT,
    charging_location TEXT,
    charging_time_mins INTEGER,
    charging_window TEXT,
    effective_from DATE,
    effective_until DATE,
    primary_route TEXT,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS trips (
    id SERIAL PRIMARY KEY,
    roster_id INTEGER REFERENCES rosters(id) ON DELETE CASCADE,
    trip_number TEXT,
    route_name TEXT,
    plan_type TEXT,
    start_point TEXT,
    end_point TEXT,
    start_time TEXT,
    end_time TEXT,
    travel_time_mins INTEGER,
    km_running REAL,
    dead_km REAL,
    total_km REAL,
    halt_time_mins INTEGER,
    total_halt_mins INTEGER,
    next_available TEXT,
    sequence INTEGER
);

CREATE TABLE IF NOT EXISTS driver_attendance (
    id SERIAL PRIMARY KEY,
    driver_id INTEGER REFERENCES drivers(id) ON DELETE CASCADE,
    date DATE NOT NULL,
    shift TEXT,
    status TEXT DEFAULT 'Present',
    steering_duty TEXT,
    driver_seq TEXT,
    roster_id INTEGER REFERENCES rosters(id) ON DELETE SET NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS bus_status_log (
    id SERIAL PRIMARY KEY,
    bus_id INTEGER REFERENCES buses(id) ON DELETE CASCADE,
    date DATE NOT NULL,
    status TEXT NOT NULL,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS daily_assignments (
    id SERIAL PRIMARY KEY,
    date DATE NOT NULL,
    roster_id INTEGER REFERENCES rosters(id) ON DELETE CASCADE,
    bus_id INTEGER REFERENCES buses(id) ON DELETE SET NULL,
    driver_id INTEGER REFERENCES drivers(id) ON DELETE SET NULL,
    source TEXT DEFAULT 'auto',
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(date, roster_id)
);

CREATE INDEX IF NOT EXISTS idx_rosters_plan_date ON rosters(plan_date);
CREATE INDEX IF NOT EXISTS idx_rosters_day_category ON rosters(day_category);
CREATE INDEX IF NOT EXISTS idx_trips_roster_id ON trips(roster_id);
CREATE INDEX IF NOT EXISTS idx_attendance_date ON driver_attendance(date);
CREATE INDEX IF NOT EXISTS idx_attendance_driver ON driver_attendance(driver_id);
CREATE INDEX IF NOT EXISTS idx_bus_status_log_bus ON bus_status_log(bus_id);
CREATE INDEX IF NOT EXISTS idx_bus_status_log_date ON bus_status_log(date);
"""

MIGRATION_V2_SQL = """
-- Add new columns to rosters (idempotent with IF NOT EXISTS via DO block)
DO $$
BEGIN
    ALTER TABLE rosters ADD COLUMN status TEXT DEFAULT 'active';
EXCEPTION WHEN duplicate_column THEN NULL;
END $$;

DO $$
BEGIN
    ALTER TABLE rosters ADD COLUMN roster_type TEXT DEFAULT 'weekday';
EXCEPTION WHEN duplicate_column THEN NULL;
END $$;

DO $$
BEGIN
    ALTER TABLE rosters ADD COLUMN label TEXT;
EXCEPTION WHEN duplicate_column THEN NULL;
END $$;

DO $$
BEGIN
    ALTER TABLE rosters ADD COLUMN night_halt TEXT;
EXCEPTION WHEN duplicate_column THEN NULL;
END $$;

DO $$
BEGIN
    ALTER TABLE rosters ADD COLUMN charging_location TEXT;
EXCEPTION WHEN duplicate_column THEN NULL;
END $$;

DO $$
BEGIN
    ALTER TABLE rosters ADD COLUMN charging_time_mins INTEGER;
EXCEPTION WHEN duplicate_column THEN NULL;
END $$;

DO $$
BEGIN
    ALTER TABLE rosters ADD COLUMN charging_window TEXT;
EXCEPTION WHEN duplicate_column THEN NULL;
END $$;

DO $$
BEGIN
    ALTER TABLE rosters ADD COLUMN effective_from DATE;
EXCEPTION WHEN duplicate_column THEN NULL;
END $$;

DO $$
BEGIN
    ALTER TABLE rosters ADD COLUMN effective_until DATE;
EXCEPTION WHEN duplicate_column THEN NULL;
END $$;

DO $$
BEGIN
    ALTER TABLE rosters ADD COLUMN primary_route TEXT;
EXCEPTION WHEN duplicate_column THEN NULL;
END $$;

DO $$
BEGIN
    ALTER TABLE rosters ADD COLUMN notes TEXT;
EXCEPTION WHEN duplicate_column THEN NULL;
END $$;

-- Add sequence to trips
DO $$
BEGIN
    ALTER TABLE trips ADD COLUMN sequence INTEGER;
EXCEPTION WHEN duplicate_column THEN NULL;
END $$;

-- Create daily_assignments table
CREATE TABLE IF NOT EXISTS daily_assignments (
    id SERIAL PRIMARY KEY,
    date DATE NOT NULL,
    roster_id INTEGER REFERENCES rosters(id) ON DELETE CASCADE,
    bus_id INTEGER REFERENCES buses(id) ON DELETE SET NULL,
    driver_id INTEGER REFERENCES drivers(id) ON DELETE SET NULL,
    source TEXT DEFAULT 'auto',
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(date, roster_id)
);

CREATE INDEX IF NOT EXISTS idx_rosters_status ON rosters(status);
CREATE INDEX IF NOT EXISTS idx_rosters_roster_type ON rosters(roster_type);
CREATE INDEX IF NOT EXISTS idx_daily_assignments_date ON daily_assignments(date);
CREATE INDEX IF NOT EXISTS idx_daily_assignments_roster ON daily_assignments(roster_id);

-- Add weekend availability columns to rosters
DO $$
BEGIN
    ALTER TABLE rosters ADD COLUMN runs_sat_135 BOOLEAN DEFAULT false;
EXCEPTION WHEN duplicate_column THEN NULL;
END $$;

DO $$
BEGIN
    ALTER TABLE rosters ADD COLUMN runs_sat_24 BOOLEAN DEFAULT false;
EXCEPTION WHEN duplicate_column THEN NULL;
END $$;

DO $$
BEGIN
    ALTER TABLE rosters ADD COLUMN runs_sunday BOOLEAN DEFAULT false;
EXCEPTION WHEN duplicate_column THEN NULL;
END $$;

DO $$
BEGIN
    ALTER TABLE rosters ADD COLUMN sat_135_plan TEXT;
EXCEPTION WHEN duplicate_column THEN NULL;
END $$;

DO $$
BEGIN
    ALTER TABLE rosters ADD COLUMN sat_24_plan TEXT;
EXCEPTION WHEN duplicate_column THEN NULL;
END $$;

DO $$
BEGIN
    ALTER TABLE rosters ADD COLUMN sunday_plan TEXT;
EXCEPTION WHEN duplicate_column THEN NULL;
END $$;

-- Add status to drivers
DO $$
BEGIN
    ALTER TABLE drivers ADD COLUMN status TEXT DEFAULT 'active';
EXCEPTION WHEN duplicate_column THEN NULL;
END $$;

-- Backfill: set status='active' where NULL, roster_type='weekday' where NULL
UPDATE rosters SET status = 'active' WHERE status IS NULL;
UPDATE rosters SET roster_type = 'weekday' WHERE roster_type IS NULL;

-- Mark drivers with active roster assignments as active, others as inactive
UPDATE drivers SET status = 'active' WHERE id IN (
    SELECT DISTINCT driver_id FROM rosters WHERE driver_id IS NOT NULL AND status = 'active'
);
UPDATE drivers SET status = 'inactive' WHERE status IS NULL OR (
    status != 'inactive' AND id NOT IN (
        SELECT DISTINCT driver_id FROM rosters WHERE driver_id IS NOT NULL AND status = 'active'
    )
);

-- Backfill primary_route from first trip's route_name
UPDATE rosters r SET primary_route = sub.route_name
FROM (
    SELECT DISTINCT ON (roster_id) roster_id, route_name
    FROM trips
    WHERE route_name IS NOT NULL
    ORDER BY roster_id, trip_number
) sub
WHERE r.id = sub.roster_id AND r.primary_route IS NULL;
"""

MIGRATION_V3_SQL = """
-- Historical daily plan: one row per trip per day (denormalized from xlsx sheets)
CREATE TABLE IF NOT EXISTS historical_daily_plan (
    id SERIAL PRIMARY KEY,
    plan_date DATE NOT NULL,
    day_name TEXT,
    roster_number TEXT NOT NULL,
    bus_type TEXT,
    trip_number INTEGER,
    trip_code TEXT,
    night_halt TEXT,
    route_name TEXT,
    plan_type TEXT,
    start_time TEXT,
    end_time TEXT,
    travel_time_mins INTEGER,
    km_running REAL,
    dead_km REAL,
    total_km REAL,
    halt_mins INTEGER,
    total_halt_mins INTEGER,
    next_available TEXT,
    charging_time TEXT,
    charging_location TEXT,
    driver_duty_hours TEXT,
    start_point TEXT,
    end_point TEXT,
    weekend_route TEXT,
    sat_135_plan TEXT,
    sat_24_plan TEXT,
    sunday_plan TEXT,
    ops_days INTEGER,
    operator TEXT,
    bus_number TEXT,
    driver_name TEXT,
    driver_mobile TEXT,
    shift TEXT,
    bus_handover_location TEXT,
    shift_end TEXT,
    shift_end_location TEXT,
    remarks TEXT,
    primary_route_tag TEXT,
    swapped_buses TEXT,
    source_sheet TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_hdp_plan_date ON historical_daily_plan(plan_date);
CREATE INDEX IF NOT EXISTS idx_hdp_roster ON historical_daily_plan(roster_number);
CREATE INDEX IF NOT EXISTS idx_hdp_bus ON historical_daily_plan(bus_number);
CREATE INDEX IF NOT EXISTS idx_hdp_driver ON historical_daily_plan(driver_name);
CREATE INDEX IF NOT EXISTS idx_hdp_route ON historical_daily_plan(route_name);
CREATE INDEX IF NOT EXISTS idx_hdp_date_roster ON historical_daily_plan(plan_date, roster_number);
"""

MIGRATION_V4_SQL = """
-- Add plan_type to trips table (per-trip ops/non-ops classification)
DO $$
BEGIN
    ALTER TABLE trips ADD COLUMN plan_type TEXT;
EXCEPTION WHEN duplicate_column THEN NULL;
END $$;

CREATE INDEX IF NOT EXISTS idx_trips_plan_type ON trips(plan_type);
"""
