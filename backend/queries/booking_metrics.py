# Per-trip booking status counts and SSK metrics
# SSK uses stage IDs (fromStageId/toStageId from meta_data) for distance calculation
# because stages are the actual tracked distance points, not from_stop_id/to_stop_id

BOOKING_METRICS_QUERY = """
WITH stop_distances AS (
    SELECT ROUTE_ID, STOP_ID, CUMULATIVE_STOP_DISTANCE
    FROM (
        SELECT ROUTE_ID, STOP_ID, CUMULATIVE_STOP_DISTANCE,
            ROW_NUMBER() OVER (PARTITION BY ROUTE_ID, STOP_ID ORDER BY audited_at DESC) AS rn
        FROM analytics.PUBLIC.routes_stop_details_audit
        WHERE ROUTE_ID IN ({route_ids_placeholder})
    ) sub
    WHERE rn = 1
),
route_lengths AS (
    SELECT
        ROUTE_ID,
        ROUND((MAX(CUMULATIVE_STOP_DISTANCE) - MIN(CUMULATIVE_STOP_DISTANCE)) / 1000.0, 2) AS route_length_km
    FROM stop_distances
    GROUP BY 1
)
SELECT
    t.route_id,
    t.trip_id,
    COUNT(DISTINCT CASE WHEN rt.status = 'SYSTEM_CANCELLATION' THEN rt.booking_id END) AS system_cancelled,
    COUNT(DISTINCT CASE WHEN rt.status = 'SYSTEM_RESCHEDULED' THEN rt.booking_id END) AS system_rescheduled,
    COUNT(DISTINCT CASE WHEN rt.status = 'USER_CANCELLED' THEN rt.booking_id END) AS user_cancelled,
    COUNT(DISTINCT CASE WHEN rt.status = 'USER_RESCHEDULED' THEN rt.booking_id END) AS user_rescheduled,
    COALESCE(SUM(CASE WHEN rt.status = 'SUCCESS' THEN
        rt.passenger_count * COALESCE(
            ROUND((drop_d.CUMULATIVE_STOP_DISTANCE - pickup_d.CUMULATIVE_STOP_DISTANCE) / 1000.0, 2), 0)
    END), 0) AS ssk,
    t.MAX_VEHICLE_CAPACITY * COALESCE(rl.route_length_km, 0) AS ask
FROM tms.public.trips t
LEFT JOIN mticketing.public.reserved_ticket rt ON rt.trip_id = t.trip_id
LEFT JOIN route_lengths rl ON rl.ROUTE_ID = t.route_id
LEFT JOIN stop_distances pickup_d
    ON pickup_d.ROUTE_ID = t.route_id
    AND pickup_d.STOP_ID = JSON_EXTRACT_PATH_TEXT(PARSE_JSON(rt.meta_data), 'fromStageId')
LEFT JOIN stop_distances drop_d
    ON drop_d.ROUTE_ID = t.route_id
    AND drop_d.STOP_ID = JSON_EXTRACT_PATH_TEXT(PARSE_JSON(rt.meta_data), 'toStageId')
WHERE DATE(DATEADD(MS, t.trip_scheduled_start, '1970-01-01') + INTERVAL '330MIN')
    BETWEEN %(start_date)s AND %(end_date)s
AND t.trip_status = 'COMPLETED'
AND t.route_id IN ({route_ids_placeholder})
GROUP BY t.route_id, t.trip_id, t.MAX_VEHICLE_CAPACITY, rl.route_length_km
"""

# Same but filtered by single route_id for slot view
TRIP_BOOKING_METRICS_QUERY = """
WITH stop_distances AS (
    SELECT ROUTE_ID, STOP_ID, CUMULATIVE_STOP_DISTANCE
    FROM (
        SELECT ROUTE_ID, STOP_ID, CUMULATIVE_STOP_DISTANCE,
            ROW_NUMBER() OVER (PARTITION BY ROUTE_ID, STOP_ID ORDER BY audited_at DESC) AS rn
        FROM analytics.PUBLIC.routes_stop_details_audit
        WHERE ROUTE_ID = %(route_id)s
    ) sub
    WHERE rn = 1
),
route_lengths AS (
    SELECT
        ROUTE_ID,
        ROUND((MAX(CUMULATIVE_STOP_DISTANCE) - MIN(CUMULATIVE_STOP_DISTANCE)) / 1000.0, 2) AS route_length_km
    FROM stop_distances
    GROUP BY 1
)
SELECT
    t.trip_id,
    COUNT(DISTINCT CASE WHEN rt.status = 'SYSTEM_CANCELLATION' THEN rt.booking_id END) AS system_cancelled,
    COUNT(DISTINCT CASE WHEN rt.status = 'SYSTEM_RESCHEDULED' THEN rt.booking_id END) AS system_rescheduled,
    COUNT(DISTINCT CASE WHEN rt.status = 'USER_CANCELLED' THEN rt.booking_id END) AS user_cancelled,
    COUNT(DISTINCT CASE WHEN rt.status = 'USER_RESCHEDULED' THEN rt.booking_id END) AS user_rescheduled,
    COALESCE(SUM(CASE WHEN rt.status = 'SUCCESS' THEN
        rt.passenger_count * COALESCE(
            ROUND((drop_d.CUMULATIVE_STOP_DISTANCE - pickup_d.CUMULATIVE_STOP_DISTANCE) / 1000.0, 2), 0)
    END), 0) AS ssk,
    t.MAX_VEHICLE_CAPACITY * COALESCE(rl.route_length_km, 0) AS ask
FROM tms.public.trips t
LEFT JOIN mticketing.public.reserved_ticket rt ON rt.trip_id = t.trip_id
LEFT JOIN route_lengths rl ON rl.ROUTE_ID = t.route_id
LEFT JOIN stop_distances pickup_d
    ON pickup_d.ROUTE_ID = t.route_id
    AND pickup_d.STOP_ID = JSON_EXTRACT_PATH_TEXT(PARSE_JSON(rt.meta_data), 'fromStageId')
LEFT JOIN stop_distances drop_d
    ON drop_d.ROUTE_ID = t.route_id
    AND drop_d.STOP_ID = JSON_EXTRACT_PATH_TEXT(PARSE_JSON(rt.meta_data), 'toStageId')
WHERE DATE(DATEADD(MS, t.trip_scheduled_start, '1970-01-01') + INTERVAL '330MIN')
    BETWEEN %(start_date)s AND %(end_date)s
AND t.trip_status = 'COMPLETED'
AND t.route_id = %(route_id)s
GROUP BY t.trip_id, t.MAX_VEHICLE_CAPACITY, rl.route_length_km
"""
