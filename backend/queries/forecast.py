# ── Daily Actuals from Snowflake ──
# Revenue (GTV), bookings, trips, buses, and route-level KM for SSK calculation

DAILY_ACTUALS_QUERY = """
WITH trip_base AS (
    SELECT DISTINCT
        s.trip_id,
        s.route_id,
        s.route_name,
        s.vehicle_no,
        DATE(s.trip_schedule_start_datetime) AS trip_date,
        s.distance_from_origin_km
    FROM misc.public.stop_arrival_report_oct s
    WHERE DATE(s.trip_schedule_start_datetime) BETWEEN %(start_date)s AND %(end_date)s
),

daily_trips AS (
    SELECT
        trip_date,
        COUNT(DISTINCT trip_id) AS total_trips,
        COUNT(DISTINCT vehicle_no) AS buses_deployed,
        SUM(distance_from_origin_km) AS total_km
    FROM trip_base
    GROUP BY trip_date
),

daily_revenue AS (
    SELECT
        DATE(DATEADD(MS, rt.trip_start_time, '1970-01-01') + INTERVAL '330MIN') AS trip_date,
        SUM(CASE WHEN rt.status = 'SUCCESS' THEN rt.fare ELSE 0 END) AS ticket_revenue,
        SUM(CASE WHEN rt.status = 'SUCCESS' THEN rt.passenger_count ELSE 0 END) AS total_passengers,
        COUNT(DISTINCT CASE WHEN rt.status = 'SUCCESS' THEN rt.booking_id END) AS total_bookings
    FROM mticketing.public.reserved_ticket rt
    WHERE DATE(DATEADD(MS, rt.trip_start_time, '1970-01-01') + INTERVAL '330MIN')
        BETWEEN %(start_date)s AND %(end_date)s
      AND rt.status = 'SUCCESS'
    GROUP BY 1
),

daily_pass_revenue AS (
    SELECT
        d.date_val AS trip_date,
        SUM(
            CASE
                WHEN d.date_val BETWEEN DATE(p.starttime) AND
                    CASE
                        WHEN (PARSE_JSON(p.meta):config:numOfTrips)::INT >= 60 THEN DATE(p.expirytime)
                        ELSE DATE(p.expirytime)
                    END
                THEN ROUND(p.fare / NULLIF(DATEDIFF('day', DATE(p.starttime), DATE(p.expirytime)), 0), 2)
                ELSE 0
            END
        ) AS pass_daily_revenue
    FROM (
        SELECT DATEADD('day', seq4(), %(start_date)s::DATE) AS date_val
        FROM TABLE(GENERATOR(ROWCOUNT => 31))
        WHERE DATEADD('day', seq4(), %(start_date)s::DATE) <= %(end_date)s::DATE
    ) d
    CROSS JOIN (
        SELECT passid, fare, starttime, expirytime, meta
        FROM mticketing.public.passtable
        WHERE status ILIKE 'SUCCESS'
          AND agency ILIKE 'CHALO BUS MUMBAI'
          AND DATE(expirytime) >= %(start_date)s
          AND DATE(starttime) <= %(end_date)s
    ) p
    WHERE d.date_val BETWEEN DATE(p.starttime) AND DATE(p.expirytime)
    GROUP BY d.date_val
)

SELECT
    dt.trip_date AS date,
    dt.total_trips,
    dt.buses_deployed,
    dt.total_km,
    COALESCE(dr.ticket_revenue, 0) AS ticket_revenue,
    COALESCE(dpr.pass_daily_revenue, 0) AS pass_revenue,
    COALESCE(dr.ticket_revenue, 0) + COALESCE(dpr.pass_daily_revenue, 0) AS gtv,
    COALESCE(dr.total_passengers, 0) AS total_passengers,
    COALESCE(dr.total_bookings, 0) AS total_bookings
FROM daily_trips dt
LEFT JOIN daily_revenue dr ON dt.trip_date = dr.trip_date
LEFT JOIN daily_pass_revenue dpr ON dt.trip_date = dpr.trip_date
ORDER BY dt.trip_date
"""

# Simpler actuals query - just ticket revenue + trips + buses
DAILY_ACTUALS_SIMPLE_QUERY = """
WITH trip_base AS (
    SELECT
        DATE(s.trip_schedule_start_datetime) AS trip_date,
        COUNT(DISTINCT s.trip_id) AS total_trips,
        COUNT(DISTINCT s.vehicle_no) AS buses_deployed
    FROM misc.public.stop_arrival_report_oct s
    WHERE DATE(s.trip_schedule_start_datetime) BETWEEN %(start_date)s AND %(end_date)s
    GROUP BY 1
),

daily_revenue AS (
    SELECT
        DATE(DATEADD(MS, rt.trip_start_time, '1970-01-01') + INTERVAL '330MIN') AS trip_date,
        SUM(CASE WHEN rt.status = 'SUCCESS' THEN rt.fare ELSE 0 END) AS ticket_revenue,
        SUM(CASE WHEN rt.status = 'SUCCESS' THEN rt.passenger_count ELSE 0 END) AS total_passengers
    FROM mticketing.public.reserved_ticket rt
    WHERE DATE(DATEADD(MS, rt.trip_start_time, '1970-01-01') + INTERVAL '330MIN')
        BETWEEN %(start_date)s AND %(end_date)s
      AND rt.status = 'SUCCESS'
    GROUP BY 1
)

SELECT
    tb.trip_date AS date,
    tb.total_trips,
    tb.buses_deployed,
    COALESCE(dr.ticket_revenue, 0) AS gtv,
    COALESCE(dr.total_passengers, 0) AS total_passengers
FROM trip_base tb
LEFT JOIN daily_revenue dr ON tb.trip_date = dr.trip_date
ORDER BY tb.trip_date
"""
