SCHEDULE_ADHERENCE_QUERY = """
WITH base AS (
    SELECT
        stop_arrival_report_oct.trip_id,
        route_id,
        route_name,
        vehicle_no,
        max_vehicle_capacity,
        pickup_stop_id,
        pickup_stop_name,
        pickup_stop_seq_number,
        route_length_km,
        original_trip_schedule_start_datetime,
        trip_schedule_start_datetime,
        CASE WHEN original_trip_schedule_start_datetime <> trip_schedule_start_datetime
             THEN datediff(minute, original_trip_schedule_start_datetime, trip_schedule_start_datetime)
             ELSE 0
        END AS dlay,
        trip_actual_start_datetime,
        trip_actual_end_time,
        dateadd('min', -dlay, pickup_stop_schedule_time) AS pickup_stop_schedule_time,
        to_char(trip_actual_start_datetime, 'day') AS weekday_name,
        CASE WHEN pickup_stop_seq_number = min_stop THEN trip_actual_start_datetime
             WHEN pickup_stop_seq_number = max_stop THEN trip_actual_end_time
             ELSE pickup_stop_arrival_time
        END AS pickup_stop_arrival_time,
        trip_schedule_start_time AS trip_slot,
        min_stop,
        max_stop
    FROM misc.public.stop_arrival_report_oct
    JOIN (
        SELECT
            trip_id,
            MIN(pickup_stop_seq_number) AS min_stop,
            MAX(pickup_stop_seq_number) AS max_stop
        FROM misc.public.stop_arrival_report_oct
        WHERE date(trip_schedule_start_datetime) BETWEEN %(start_date)s AND %(end_date)s
        GROUP BY 1
    ) b ON stop_arrival_report_oct.trip_id = b.trip_id
    WHERE date(trip_schedule_start_datetime) BETWEEN %(start_date)s AND %(end_date)s
),

riderships AS (
    SELECT
        date(to_timestamp(rt.trip_start_time/1000) + interval '330 minutes') AS date,
        rt.trip_id,
        rt.route_id,
        rt.from_stop_id,
        SUM(CASE WHEN rt.status = 'SUCCESS' THEN rt.passenger_count END) AS bookings,
        COUNT(DISTINCT CASE WHEN rtp.status = 'valid' THEN rtp.booking_id END) AS validated_bookings,
        COUNT(DISTINCT rtp.booking_id) AS attempted_bookings
    FROM mticketing.public.reserved_ticket AS rt
    JOIN tms.public.trips ON rt.trip_id = trips.trip_id
    LEFT JOIN mticketing.public.RESERVED_TICKET_PUNCH rtp ON rtp.booking_id = rt.booking_id
    WHERE DATE(DATEADD(MS, trip_start_time, '1970-01-01') + INTERVAL '330MIN')
        BETWEEN %(start_date)s AND %(end_date)s
    AND rt.status = 'SUCCESS'
    AND trips.trip_status = 'COMPLETED'
    GROUP BY 1,2,3,4
),

detail AS (
    SELECT DISTINCT
        base.*,
        datediff(seconds, pickup_stop_schedule_time, pickup_stop_arrival_time) AS delay_diff,
        CASE WHEN pickup_stop_schedule_time IS NOT NULL AND pickup_stop_arrival_time IS NOT NULL
             THEN CASE WHEN pickup_stop_schedule_time <= pickup_stop_arrival_time
                       THEN to_timestamp(datediff(second, pickup_stop_schedule_time, pickup_stop_arrival_time))::time
                       ELSE to_timestamp(datediff(second, pickup_stop_arrival_time, pickup_stop_schedule_time))::time
                       END
        END AS diff,
        CASE WHEN pickup_stop_schedule_time IS NOT NULL AND pickup_stop_arrival_time IS NOT NULL
             THEN CASE WHEN pickup_stop_schedule_time <= pickup_stop_arrival_time
                            AND to_timestamp(datediff(second, pickup_stop_schedule_time, pickup_stop_arrival_time)) <= ('00:10:00')::time
                       THEN 'On Time'
                       WHEN pickup_stop_schedule_time <= pickup_stop_arrival_time
                            AND to_timestamp(datediff(second, pickup_stop_schedule_time, pickup_stop_arrival_time)) > ('00:10:00')::time
                       THEN 'Delayed'
                       WHEN pickup_stop_schedule_time > pickup_stop_arrival_time
                            AND to_timestamp(datediff(second, pickup_stop_arrival_time, pickup_stop_schedule_time)) <= ('00:03:00')::time
                       THEN 'On Time'
                       WHEN pickup_stop_schedule_time > pickup_stop_arrival_time
                            AND to_timestamp(datediff(second, pickup_stop_arrival_time, pickup_stop_schedule_time)) > ('00:03:00')::time
                       THEN 'Before Time'
                       END
             ELSE 'GPS Missing'
        END AS status,
        CASE WHEN status = 'On Time' THEN 1 ELSE 0 END AS adherence,
        CASE WHEN status = 'On Time' THEN 1
             WHEN status IN ('Delayed', 'Before Time') THEN 0
        END AS adherence_without_gps,
        bookings,
        validated_bookings,
        attempted_bookings
    FROM base
    LEFT JOIN riderships ON base.trip_id = riderships.trip_id
                         AND base.pickup_stop_id = riderships.from_stop_id
),

trip_travel_raw AS (
    SELECT
        trip_id,
        route_id,
        date(date_trunc('day', trip_schedule_start_datetime)) AS date,
        trip_actual_start_datetime,
        max_stop - min_stop + 1 AS stop_count,
        MAX(CASE WHEN pickup_stop_seq_number = min_stop THEN pickup_stop_schedule_time END) AS first_sched,
        MAX(CASE WHEN pickup_stop_seq_number = max_stop THEN pickup_stop_schedule_time END) AS last_sched,
        MAX(CASE WHEN pickup_stop_seq_number = max_stop THEN pickup_stop_arrival_time END) AS last_actual,
        MAX(CASE WHEN pickup_stop_seq_number = max_stop - 1 THEN pickup_stop_schedule_time END) AS penult_sched,
        MAX(CASE WHEN pickup_stop_seq_number = max_stop - 1 THEN pickup_stop_arrival_time END) AS penult_actual,
        MAX(CASE WHEN pickup_stop_seq_number = max_stop - 2 THEN pickup_stop_schedule_time END) AS penult2_sched,
        MAX(CASE WHEN pickup_stop_seq_number = max_stop - 2 THEN pickup_stop_arrival_time END) AS penult2_actual
    FROM base
    WHERE trip_actual_start_datetime IS NOT NULL
    GROUP BY 1, 2, 3, 4, min_stop, max_stop
),
trip_travel AS (
    SELECT
        trip_id,
        route_id,
        date,
        -- Scheduled TT: >10 stops = first to penultimate, <=10 = first to last
        ROUND(
            CASE
                WHEN stop_count > 10 THEN datediff(second, first_sched, penult_sched) / 60.0
                ELSE datediff(second, first_sched, last_sched) / 60.0
            END, 1
        ) AS scheduled_travel_time_min,
        -- Actual TT
        ROUND(
            CASE
                -- >10 stops: use penultimate (driver often doesn't end trip at last stop)
                WHEN stop_count > 10 AND penult_actual IS NOT NULL THEN
                    datediff(second, trip_actual_start_datetime, penult_actual) / 60.0
                -- >10 stops: penultimate GPS missing, extrapolate from last-but-2nd
                WHEN stop_count > 10 AND penult_actual IS NULL AND penult2_actual IS NOT NULL THEN
                    datediff(second, trip_actual_start_datetime, penult2_actual) / 60.0
                    * datediff(second, first_sched, penult_sched)
                    / NULLIF(datediff(second, first_sched, penult2_sched), 0)
                -- <=10 stops: use last stop, fallback to penultimate if GPS missing
                WHEN stop_count <= 10 AND last_actual IS NOT NULL THEN
                    datediff(second, trip_actual_start_datetime, last_actual) / 60.0
                WHEN stop_count <= 10 AND last_actual IS NULL AND penult_actual IS NOT NULL THEN
                    datediff(second, trip_actual_start_datetime, penult_actual) / 60.0
            END, 1
        ) AS travel_time_min
    FROM trip_travel_raw
)

SELECT
    date(date_trunc('day', d.pickup_stop_schedule_time)) AS date,
    d.route_id,
    d.route_name,
    to_char(d.pickup_stop_schedule_time, 'Dy') AS day_of_week,
    CASE WHEN to_char(d.pickup_stop_schedule_time, 'Dy') IN ('Sat', 'Sun') THEN 'Weekend' ELSE 'Weekday' END AS day_type,
    EXTRACT(HOUR FROM d.pickup_stop_schedule_time) AS hour,
    CASE WHEN EXTRACT(HOUR FROM d.pickup_stop_schedule_time) < 12 THEN 'Morning'
         WHEN EXTRACT(HOUR FROM d.pickup_stop_schedule_time) < 17 THEN 'Afternoon'
         ELSE 'Evening'
    END AS time_of_day,
    SUM(d.bookings) AS bookings,
    ROUND(COUNT(CASE WHEN d.status = 'On Time' THEN d.adherence_without_gps END)::decimal / NULLIF(COUNT(d.adherence_without_gps), 0), 4) AS on_time_perc,
    ROUND(COUNT(CASE WHEN d.status = 'Before Time' THEN d.adherence END)::decimal / NULLIF(COUNT(d.adherence), 0), 4) AS before_time_perc,
    ROUND(COUNT(CASE WHEN d.status = 'Delayed' THEN d.adherence END)::decimal / NULLIF(COUNT(d.adherence), 0), 4) AS delayed_perc,
    ROUND(COUNT(CASE WHEN d.status = 'GPS Missing' THEN d.adherence END)::decimal / NULLIF(COUNT(d.adherence), 0), 4) AS gps_missing_perc,
    ROUND(AVG(tt.scheduled_travel_time_min), 1) AS avg_scheduled_travel_time_min,
    ROUND(AVG(tt.travel_time_min), 1) AS avg_travel_time_min,
    SUM(d.validated_bookings) AS validated_bookings,
    SUM(d.attempted_bookings) AS attempted_bookings
FROM detail d
LEFT JOIN trip_travel tt ON d.trip_id = tt.trip_id AND d.route_id = tt.route_id
WHERE d.bookings >= 1
GROUP BY 1, 2, 3, 4, 5, 6, 7
ORDER BY 1, 3 DESC
"""
