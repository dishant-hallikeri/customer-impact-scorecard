BUSWISE_DAILY_METRICS_QUERY = """
WITH trip_base AS (
    SELECT DISTINCT
        s.trip_id,
        s.route_id,
        s.route_name,
        s.vehicle_no,
        DATE(s.trip_schedule_start_datetime) AS trip_date
    FROM misc.public.stop_arrival_report_oct s
    WHERE DATE(s.trip_schedule_start_datetime) BETWEEN %(start_date)s AND %(end_date)s
),

riderships AS (
    SELECT
        rt.trip_id,
        rt.route_id,
        DATE(DATEADD(MS, rt.trip_start_time, '1970-01-01') + INTERVAL '330MIN') AS trip_date,
        SUM(CASE WHEN rt.status = 'SUCCESS' THEN rt.passenger_count ELSE 0 END) AS bookings
    FROM mticketing.public.reserved_ticket rt
    WHERE DATE(DATEADD(MS, rt.trip_start_time, '1970-01-01') + INTERVAL '330MIN')
        BETWEEN %(start_date)s AND %(end_date)s
      AND rt.status = 'SUCCESS'
    GROUP BY 1, 2, 3
)

SELECT
    tb.trip_date AS date,
    tb.route_id,
    tb.route_name,
    tb.vehicle_no AS bus_number,
    COUNT(DISTINCT tb.trip_id) AS total_trips,
    COALESCE(SUM(r.bookings), 0) AS total_bookings,
    ROUND(COALESCE(SUM(r.bookings), 0)::DECIMAL /
        NULLIF(COUNT(DISTINCT tb.trip_id), 0), 1) AS avg_bookings_per_trip
FROM trip_base tb
LEFT JOIN riderships r ON tb.trip_id = r.trip_id AND tb.route_id = r.route_id
GROUP BY 1, 2, 3, 4
ORDER BY 1 DESC, total_bookings DESC
"""
