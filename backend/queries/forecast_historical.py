"""
Snowflake query for historical route-level daily actuals (SSK, ASK, revenue, ridership).
Adapted from 'forecast specific bookings card.sql' — grouped by route_id instead of route_type.
"""

HISTORICAL_ROUTE_DAILY_QUERY = """
WITH ask_route_length AS (
    SELECT
        DATE(RSD.date) AS date,
        RSD.ROUTE_ID,
        RSD.ROUTE_NAME,
        MAX(ROUND((dist.CUMULATIVE_STOP_DISTANCE - RSD.CUMULATIVE_STOP_DISTANCE)/1000.0, 2)) AS route_length_km
    FROM misc.public.ssk_historic_raw RSD
    JOIN misc.public.ssk_historic_raw dist
        ON RSD.ROUTE_ID = dist.ROUTE_ID
        AND RSD.STOP_SEQ_NUMBER < dist.STOP_SEQ_NUMBER
        AND DATE(RSD.date) = DATE(dist.date)
    WHERE DATE(RSD.date) <= DATE('2024-02-13')
    GROUP BY 1, 2, 3

    UNION ALL

    SELECT
        DATE(RSD.audited_at + INTERVAL '330 MIN') AS date,
        RSD.ROUTE_ID,
        RSD.ROUTE_NAME,
        MAX(ROUND((dist.CUMULATIVE_STOP_DISTANCE - RSD.CUMULATIVE_STOP_DISTANCE)/1000.0, 2)) AS route_length_km
    FROM analytics.PUBLIC.routes_stop_details_audit RSD
    JOIN analytics.PUBLIC.routes_stop_details_audit dist
        ON RSD.ROUTE_ID = dist.ROUTE_ID
        AND RSD.STOP_SEQ_NUMBER < dist.STOP_SEQ_NUMBER
        AND DATE(RSD.audited_at + INTERVAL '330 MIN') = DATE(dist.audited_at + INTERVAL '330 MIN')
    WHERE DATE(RSD.audited_at + INTERVAL '330 MIN') > DATE('2024-02-13')
    GROUP BY 1, 2, 3

    UNION ALL

    SELECT
        DATE('2025-06-17') AS date,
        RSD.ROUTE_ID,
        RSD.ROUTE_NAME,
        MAX(ROUND((dist.CUMULATIVE_STOP_DISTANCE - RSD.CUMULATIVE_STOP_DISTANCE)/1000.0, 2)) AS route_length_km
    FROM analytics.PUBLIC.routes_stop_details_audit RSD
    JOIN analytics.PUBLIC.routes_stop_details_audit dist
        ON RSD.ROUTE_ID = dist.ROUTE_ID
        AND RSD.STOP_SEQ_NUMBER < dist.STOP_SEQ_NUMBER
        AND DATE(RSD.audited_at + INTERVAL '330 MIN') = DATE(dist.audited_at + INTERVAL '330 MIN')
    WHERE DATE(RSD.audited_at + INTERVAL '330 MIN') = DATE('2025-06-16')
    GROUP BY 1, 2, 3

    UNION ALL

    SELECT
        DATE('2025-06-28') AS date,
        RSD.ROUTE_ID,
        RSD.ROUTE_NAME,
        MAX(ROUND((dist.CUMULATIVE_STOP_DISTANCE - RSD.CUMULATIVE_STOP_DISTANCE)/1000.0, 2)) AS route_length_km
    FROM analytics.PUBLIC.routes_stop_details_audit RSD
    JOIN analytics.PUBLIC.routes_stop_details_audit dist
        ON RSD.ROUTE_ID = dist.ROUTE_ID
        AND RSD.STOP_SEQ_NUMBER < dist.STOP_SEQ_NUMBER
        AND DATE(RSD.audited_at + INTERVAL '330 MIN') = DATE(dist.audited_at + INTERVAL '330 MIN')
    WHERE DATE(RSD.audited_at + INTERVAL '330 MIN') = DATE('2025-06-27')
    GROUP BY 1, 2, 3
),

stop_length AS (
    SELECT DISTINCT
        DATE(RSD.date) AS date,
        RSD.ROUTE_ID,
        RSD.STOP_ID AS PICKUP_STOP_ID,
        dist.STOP_ID AS DROP_STOP_ID,
        ROUND((dist.CUMULATIVE_STOP_DISTANCE - RSD.CUMULATIVE_STOP_DISTANCE)/1000.0, 2) AS travel_distance_km
    FROM MISC.public.ssk_historic_raw RSD
    LEFT JOIN MISC.PUBLIC.ssk_historic_raw dist
        ON RSD.ROUTE_ID = dist.ROUTE_ID
        AND RSD.STOP_SEQ_NUMBER < dist.STOP_SEQ_NUMBER
        AND DATE(RSD.date) = DATE(dist.date)
    WHERE DATE(RSD.date) <= DATE('2024-02-13')

    UNION ALL

    SELECT DISTINCT
        DATE(RSD.audited_at + INTERVAL '330 MIN') AS date,
        RSD.ROUTE_ID,
        RSD.STOP_ID AS PICKUP_STOP_ID,
        dist.STOP_ID AS DROP_STOP_ID,
        ROUND((dist.CUMULATIVE_STOP_DISTANCE - RSD.CUMULATIVE_STOP_DISTANCE)/1000.0, 2) AS travel_distance_km
    FROM analytics.PUBLIC.routes_stop_details_audit RSD
    LEFT JOIN analytics.PUBLIC.routes_stop_details_audit dist
        ON RSD.ROUTE_ID = dist.ROUTE_ID
        AND RSD.STOP_SEQ_NUMBER < dist.STOP_SEQ_NUMBER
        AND DATE(RSD.audited_at + INTERVAL '330 MIN') = DATE(dist.audited_at + INTERVAL '330 MIN')
    WHERE DATE(RSD.audited_at + INTERVAL '330 MIN') > DATE('2024-02-13')

    UNION ALL

    SELECT DISTINCT
        DATE('2025-06-17') AS date,
        RSD.ROUTE_ID,
        RSD.STOP_ID AS PICKUP_STOP_ID,
        dist.STOP_ID AS DROP_STOP_ID,
        ROUND((dist.CUMULATIVE_STOP_DISTANCE - RSD.CUMULATIVE_STOP_DISTANCE)/1000.0, 2) AS travel_distance_km
    FROM analytics.PUBLIC.routes_stop_details_audit RSD
    LEFT JOIN analytics.PUBLIC.routes_stop_details_audit dist
        ON RSD.ROUTE_ID = dist.ROUTE_ID
        AND RSD.STOP_SEQ_NUMBER < dist.STOP_SEQ_NUMBER
        AND DATE(RSD.audited_at + INTERVAL '330 MIN') = DATE(dist.audited_at + INTERVAL '330 MIN')
    WHERE DATE(RSD.audited_at + INTERVAL '330 MIN') = DATE('2025-06-16')

    UNION ALL

    SELECT DISTINCT
        DATE('2025-06-28') AS date,
        RSD.ROUTE_ID,
        RSD.STOP_ID AS PICKUP_STOP_ID,
        dist.STOP_ID AS DROP_STOP_ID,
        ROUND((dist.CUMULATIVE_STOP_DISTANCE - RSD.CUMULATIVE_STOP_DISTANCE)/1000.0, 2) AS travel_distance_km
    FROM analytics.PUBLIC.routes_stop_details_audit RSD
    LEFT JOIN analytics.PUBLIC.routes_stop_details_audit dist
        ON RSD.ROUTE_ID = dist.ROUTE_ID
        AND RSD.STOP_SEQ_NUMBER < dist.STOP_SEQ_NUMBER
        AND DATE(RSD.audited_at + INTERVAL '330 MIN') = DATE(dist.audited_at + INTERVAL '330 MIN')
    WHERE DATE(RSD.audited_at + INTERVAL '330 MIN') = DATE('2025-06-27')
),

ask AS (
    SELECT
        DATE(DATEADD(MS, trip_scheduled_start, '1970-01-01') + INTERVAL '330MIN') AS trip_date,
        trip.route_id,
        trip.route_id AS route_name,
        trip_id,
        route_length_km,
        DATEADD(MS, trip_scheduled_start, '1970-01-01') + INTERVAL '330MIN' AS slot,
        (trip.MAX_VEHICLE_CAPACITY * route_length_km) AS ask_total,
        ROW_NUMBER() OVER(PARTITION BY trip_date, trip.ROUTE_ID ORDER BY slot DESC) AS rn,
        ROW_NUMBER() OVER(PARTITION BY trip_date, trip.ROUTE_ID ORDER BY slot) AS rn1,
        CASE WHEN rn = 1 THEN slot + INTERVAL '180 minutes' ELSE slot END AS slot1,
        COALESCE(LAG(slot) OVER(PARTITION BY trip_date, trip.ROUTE_ID ORDER BY slot ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING), trip_date) AS prev_slot,
        CASE WHEN rn1 = 1 THEN prev_slot - INTERVAL '180 minutes' ELSE prev_slot END AS prev_slot1,
        SUM(trip.MAX_VEHICLE_CAPACITY * route_length_km) AS ASK,
        SUM(trip.MAX_VEHICLE_CAPACITY) AS seats
    FROM TMS.public.TRIPS trip
    LEFT JOIN ask_route_length arl
        ON trip.ROUTE_ID = arl.ROUTE_ID
        AND DATE(DATEADD(MS, trip_scheduled_start, '1970-01-01') + INTERVAL '330MIN') = arl.date
    WHERE
        DATE(DATEADD(MS, trip_scheduled_start, '1970-01-01') + INTERVAL '330MIN')
            BETWEEN %(lookback_start)s AND %(lookback_end)s
        AND trip_status <> 'CANCELLED'
        AND trip.route_id NOT IN (
            'AeSFIKLC','UypyUrvV','GQxuSPHe','rkrcbFLg','BStmGepj',
            'GQxuSPHe','NtTWitop','YoFuvdfu','kzzsdwqw','JfbfLnlk',
            'NjnkONhN','bXYhljmE','vCxJRbDB','afuOmtiz','kGHrcQzh',
            'dhoHcBEX','qyAEWpOv','EeJUZTCY'
        )
    GROUP BY 1, 2, 3, 4, 5, 6, 7
),

etim_bookings AS (
    SELECT
        DATE(ride_time + INTERVAL '330 MIN') AS ticket_date1,
        DATEADD(
            minute,
            -(EXTRACT(minute FROM ride_time + INTERVAL '330 MIN') %% 15),
            DATE_TRUNC('minute', ride_time + INTERVAL '330 MIN')
        ) AS trip_time,
        NULL AS trip_id,
        'ppr' AS booking_mode,
        ride.route_id,
        ride.from_stop_id,
        ride.to_stop_id,
        ROW_NUMBER() OVER(PARTITION BY ticket_date1, ride.ROUTE_ID ORDER BY trip_time) AS rn2,
        SUM(ride.Passenger_count) AS Riderships,
        ROUND(SUM(tt.paid_amount_with_gst)) AS Revenue
    FROM afcs.public.ride
    JOIN afcs.public.ticket tt ON tt.id = ride.ticket_id
    WHERE
        ride.waybill_number IN (
            SELECT waybillnumber
            FROM afcs.public.tblwaybill
            WHERE status IN ('running', 'completed')
                AND agency_name LIKE 'Chalo Bus Mumbai'
                AND waybill_type IN ('GROUND_TICKET', 'CONDUCTOR')
        )
        AND DATE(ride_time + INTERVAL '330 MIN') BETWEEN %(lookback_start)s AND %(lookback_end)s
        AND ride.primary_payment_mode <> 2
    GROUP BY 1, 2, 3, 4, 5, 6, 7
),

etim_bookings_processed AS (
    SELECT
        ask.trip_date,
        ask.slot,
        ask.trip_id,
        ask.ROUTE_ID,
        ask.route_length_km,
        ask.ask_total,
        ask.seats,
        eb.booking_mode,
        eb.from_stop_id,
        eb.to_stop_id,
        eb.Riderships,
        eb.revenue
    FROM ask
    LEFT JOIN etim_bookings eb
        ON eb.ticket_date1 = ask.trip_date
        AND eb.ROUTE_ID = ask.ROUTE_ID
        AND CASE
            WHEN ask.rn1 = 1 AND rn > 1 THEN eb.trip_time + INTERVAL '1 second' BETWEEN ask.prev_slot1 AND ask.slot
            WHEN ask.rn > 1 AND rn1 > 1 THEN eb.trip_time + INTERVAL '1 second' BETWEEN ask.prev_slot AND ask.slot
            WHEN ask.rn = 1 AND rn1 > 1 THEN eb.trip_time + INTERVAL '1 second' BETWEEN ask.prev_slot AND ask.slot1
            WHEN ask.rn1 = 1 AND ask.rn = 1 THEN eb.trip_time + INTERVAL '1 second' BETWEEN ask.prev_slot1 AND ask.slot1
        END
),

prebookings AS (
    SELECT
        ask.trip_date,
        ask.slot,
        ask.trip_id,
        ask.ROUTE_ID,
        ask.route_length_km,
        ask.ask_total,
        ask.seats,
        CASE WHEN rt.booking_mode = 'pass' THEN 'pass' ELSE 'ppr' END AS booking_mode,
        JSON_EXTRACT_PATH_TEXT(PARSE_JSON(meta_data), 'fromStageId') AS from_stop_id,
        JSON_EXTRACT_PATH_TEXT(PARSE_JSON(meta_data), 'toStageId') AS to_stop_id,
        SUM(RT.Passenger_count) AS Riderships,
        SUM(CASE
            WHEN prr.booking_id IS NOT NULL
            THEN ROUND(p.fare / (CASE WHEN (PARSE_JSON(meta):config:numOfTrips)::numeric < 0 OR (PARSE_JSON(meta):config:numOfTrips)::numeric >= 40 THEN 50 ELSE (PARSE_JSON(meta):config:numOfTrips)::numeric END), 2)
            ELSE ROUND(RT.fare/100, 2)
        END) AS revenue
    FROM mticketing.public.reserved_ticket AS RT
    LEFT JOIN ask ON ask.trip_id = rt.trip_id
    LEFT JOIN mticketing.public.pass_reserved_ride prr
        ON RT.booking_id = prr.booking_id AND RT.booking_mode = 'pass'
    LEFT JOIN mticketing.public.passtable p
        ON prr.pass_id = p.passid
    LEFT JOIN tms.public.WAYBILL_INFO ON RT.TRIP_ID = WAYBILL_INFO.TRIP_ID
    WHERE
        DATE(DATEADD(MS, trip_start_time, '1970-01-01') + INTERVAL '330MIN')
            BETWEEN %(lookback_start)s AND %(lookback_end)s
        AND RT.status = 'SUCCESS'
    GROUP BY 1, 2, 3, 4, 5, 6, 7, 8, 9, 10
),

bookings AS (
    SELECT * FROM etim_bookings_processed
    UNION ALL
    SELECT * FROM prebookings
),

ssk_inclusive AS (
    SELECT
        b.*,
        stop.travel_distance_km * COALESCE(Riderships, 0) AS SSK
    FROM bookings b
    LEFT JOIN stop_length AS stop
        ON stop.date = b.trip_date
        AND stop.ROUTE_ID = b.ROUTE_ID
        AND stop.PICKUP_STOP_ID = b.from_stop_id
        AND stop.DROP_STOP_ID = b.to_stop_id
),

-- Trip-level metrics (ASK, seats, trip count) — one row per trip, no booking inflation
trip_agg AS (
    SELECT
        a.trip_date,
        a.route_id,
        EXTRACT(HOUR FROM a.slot) AS slot_hour,
        SUM(a.ask_total) AS ask_total,
        COUNT(DISTINCT a.trip_id) AS trips,
        SUM(a.seats) AS seats
    FROM ask a
    GROUP BY 1, 2, 3
),

-- Booking-level metrics (SSK, ridership, revenue)
booking_agg AS (
    SELECT
        s.trip_date,
        s.route_id,
        EXTRACT(HOUR FROM s.slot) AS slot_hour,
        SUM(s.SSK) AS total_ssk,
        SUM(s.Riderships) AS total_ridership,
        SUM(s.Revenue) AS total_revenue
    FROM ssk_inclusive s
    GROUP BY 1, 2, 3
)

SELECT
    t.trip_date,
    t.route_id,
    t.slot_hour,
    t.ask_total,
    COALESCE(b.total_ssk, 0) AS total_ssk,
    CASE WHEN t.ask_total > 0 THEN COALESCE(b.total_ssk, 0) / t.ask_total ELSE 0 END AS ssk_pct,
    COALESCE(b.total_ridership, 0) AS total_ridership,
    COALESCE(b.total_revenue, 0) AS total_revenue,
    t.trips,
    t.seats
FROM trip_agg t
LEFT JOIN booking_agg b
    ON t.trip_date = b.trip_date
    AND t.route_id = b.route_id
    AND t.slot_hour = b.slot_hour
ORDER BY 1, 2, 3
"""
