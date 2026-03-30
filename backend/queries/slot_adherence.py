SLOT_ADHERENCE_QUERY = """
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
          AND route_id = %(route_id)s
        GROUP BY 1
    ) b ON stop_arrival_report_oct.trip_id = b.trip_id
    WHERE date(trip_schedule_start_datetime) BETWEEN %(start_date)s AND %(end_date)s
      AND route_id = %(route_id)s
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
    AND rt.route_id = %(route_id)s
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
    GROUP BY 1, 2, min_stop, max_stop
),
trip_travel AS (
    SELECT
        trip_id,
        ROUND(
            CASE
                WHEN stop_count > 10 THEN datediff(second, first_sched, penult_sched) / 60.0
                ELSE datediff(second, first_sched, last_sched) / 60.0
            END, 1
        ) AS scheduled_tt_min,
        ROUND(
            CASE
                WHEN stop_count > 10 AND penult_actual IS NOT NULL THEN
                    datediff(second, trip_actual_start_datetime, penult_actual) / 60.0
                WHEN stop_count > 10 AND penult_actual IS NULL AND penult2_actual IS NOT NULL THEN
                    datediff(second, trip_actual_start_datetime, penult2_actual) / 60.0
                    * datediff(second, first_sched, penult_sched)
                    / NULLIF(datediff(second, first_sched, penult2_sched), 0)
                WHEN stop_count <= 10 AND last_actual IS NOT NULL THEN
                    datediff(second, trip_actual_start_datetime, last_actual) / 60.0
                WHEN stop_count <= 10 AND last_actual IS NULL AND penult_actual IS NOT NULL THEN
                    datediff(second, trip_actual_start_datetime, penult_actual) / 60.0
            END, 1
        ) AS actual_tt_min
    FROM trip_travel_raw
)

SELECT
    date(date_trunc('day', d.pickup_stop_schedule_time)) AS date,
    d.trip_slot::varchar AS slot,
    d.trip_id,
    SUM(d.bookings) AS bookings,
    COUNT(CASE WHEN d.status = 'On Time' THEN d.adherence_without_gps END) AS on_time_stops,
    COUNT(d.adherence_without_gps) AS total_stops_excl_gps,
    COUNT(CASE WHEN d.status = 'Before Time' THEN d.adherence END) AS before_time_stops,
    COUNT(CASE WHEN d.status = 'Delayed' THEN d.adherence END) AS delayed_stops,
    COUNT(CASE WHEN d.status = 'GPS Missing' THEN d.adherence END) AS gps_missing_stops,
    COUNT(d.adherence) AS total_stops,
    ROUND(AVG(CASE WHEN d.delay_diff > 0 AND d.bookings >= 1 THEN d.delay_diff END) / 60.0, 1) AS avg_delay_min,
    tt.scheduled_tt_min,
    tt.actual_tt_min,
    ROUND(tt.actual_tt_min - tt.scheduled_tt_min, 1) AS excess_tt_min,
    SUM(d.validated_bookings) AS validated_bookings,
    SUM(d.attempted_bookings) AS attempted_bookings
FROM detail d
LEFT JOIN trip_travel tt ON d.trip_id = tt.trip_id
WHERE d.bookings >= 1
GROUP BY 1, 2, 3, tt.scheduled_tt_min, tt.actual_tt_min
ORDER BY 1, 2
"""


STOP_DETAIL_QUERY = """
WITH base AS (
    SELECT
        stop_arrival_report_oct.trip_id,
        route_id,
        route_name,
        vehicle_no,
        pickup_stop_id,
        pickup_stop_name,
        pickup_stop_seq_number,
        original_trip_schedule_start_datetime,
        trip_schedule_start_datetime,
        CASE WHEN original_trip_schedule_start_datetime <> trip_schedule_start_datetime
             THEN datediff(minute, original_trip_schedule_start_datetime, trip_schedule_start_datetime)
             ELSE 0
        END AS dlay,
        trip_actual_start_datetime,
        trip_actual_end_time,
        dateadd('min', -dlay, pickup_stop_schedule_time) AS pickup_stop_schedule_time,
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
        WHERE trip_id = %(trip_id)s
        GROUP BY 1
    ) b ON stop_arrival_report_oct.trip_id = b.trip_id
    WHERE stop_arrival_report_oct.trip_id = %(trip_id)s
),

stop_distances AS (
    SELECT ROUTE_ID, STOP_ID, CUMULATIVE_STOP_DISTANCE
    FROM (
        SELECT ROUTE_ID, STOP_ID, CUMULATIVE_STOP_DISTANCE,
            ROW_NUMBER() OVER (PARTITION BY ROUTE_ID, STOP_ID ORDER BY audited_at DESC) AS rn
        FROM analytics.PUBLIC.routes_stop_details_audit
        WHERE ROUTE_ID = (SELECT DISTINCT route_id FROM base)
    ) sub
    WHERE rn = 1
),

origin_distance AS (
    SELECT sd.CUMULATIVE_STOP_DISTANCE AS origin_dist
    FROM base b
    JOIN stop_distances sd ON b.route_id = sd.ROUTE_ID AND b.pickup_stop_id = sd.STOP_ID
    WHERE b.pickup_stop_seq_number = b.min_stop
    LIMIT 1
)

SELECT
    b.pickup_stop_seq_number AS stop_seq,
    b.pickup_stop_name AS stop_name,
    b.pickup_stop_id AS stop_id,
    to_char(b.pickup_stop_schedule_time, 'HH24:MI:SS') AS scheduled_time,
    to_char(b.pickup_stop_arrival_time, 'HH24:MI:SS') AS actual_time,
    CASE WHEN b.pickup_stop_schedule_time IS NOT NULL AND b.pickup_stop_arrival_time IS NOT NULL
         THEN ROUND(datediff(seconds, b.pickup_stop_schedule_time, b.pickup_stop_arrival_time) / 60.0, 1)
    END AS delay_min,
    CASE WHEN b.pickup_stop_seq_number = b.min_stop THEN 0
         ELSE ROUND(datediff(seconds, b.trip_actual_start_datetime, b.pickup_stop_arrival_time) / 60.0, 1)
    END AS travel_time_min,
    ROUND((COALESCE(sd.CUMULATIVE_STOP_DISTANCE, 0) - COALESCE(od.origin_dist, 0)) / 1000.0, 1) AS km_from_origin,
    CASE WHEN b.pickup_stop_schedule_time IS NOT NULL AND b.pickup_stop_arrival_time IS NOT NULL
         THEN CASE WHEN b.pickup_stop_schedule_time <= b.pickup_stop_arrival_time
                        AND datediff(second, b.pickup_stop_schedule_time, b.pickup_stop_arrival_time) <= 600
                   THEN 'On Time'
                   WHEN b.pickup_stop_schedule_time <= b.pickup_stop_arrival_time
                        AND datediff(second, b.pickup_stop_schedule_time, b.pickup_stop_arrival_time) > 600
                   THEN 'Delayed'
                   WHEN b.pickup_stop_schedule_time > b.pickup_stop_arrival_time
                        AND datediff(second, b.pickup_stop_arrival_time, b.pickup_stop_schedule_time) <= 180
                   THEN 'On Time'
                   WHEN b.pickup_stop_schedule_time > b.pickup_stop_arrival_time
                        AND datediff(second, b.pickup_stop_arrival_time, b.pickup_stop_schedule_time) > 180
                   THEN 'Before Time'
                   END
         ELSE 'GPS Missing'
    END AS status,
    b.vehicle_no,
    board.boarding AS boarding,
    deboard.deboarding AS deboarding,
    board.validated_bookings,
    board.attempted_bookings
FROM base b
LEFT JOIN stop_distances sd ON b.route_id = sd.ROUTE_ID AND b.pickup_stop_id = sd.STOP_ID
CROSS JOIN origin_distance od
LEFT JOIN (
    SELECT rt.from_stop_id,
        SUM(rt.passenger_count) AS boarding,
        COUNT(DISTINCT CASE WHEN rtp.status = 'valid' THEN rtp.booking_id END) AS validated_bookings,
        COUNT(DISTINCT rtp.booking_id) AS attempted_bookings
    FROM mticketing.public.reserved_ticket rt
    LEFT JOIN mticketing.public.RESERVED_TICKET_PUNCH rtp ON rtp.booking_id = rt.booking_id
    WHERE rt.trip_id = %(trip_id)s AND rt.status = 'SUCCESS'
    GROUP BY rt.from_stop_id
) board ON b.pickup_stop_id = board.from_stop_id
LEFT JOIN (
    SELECT to_stop_id, SUM(passenger_count) AS deboarding
    FROM mticketing.public.reserved_ticket
    WHERE trip_id = %(trip_id)s AND status = 'SUCCESS'
    GROUP BY to_stop_id
) deboard ON b.pickup_stop_id = deboard.to_stop_id
ORDER BY b.pickup_stop_seq_number
"""
