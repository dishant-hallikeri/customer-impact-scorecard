# Query 1: Only cancelled trips with details (matches user's SQL)
CANCELLED_TRIPS_QUERY = """
SELECT
    date(TO_TIMESTAMP(trip_scheduled_start/1000) + INTERVAL '330 minutes') AS date,
    trips.ROUTE_ID,
    trips.TRIP_ID,
    to_char(TO_TIMESTAMP(trip_scheduled_start/1000) + INTERVAL '330 minutes', 'HH24:MI') AS scheduled_time,
    cancellation_reason,
    wi.VEHICLE_NO,
    COUNT(DISTINCT rt.booking_id) AS impacted_bookings
FROM tms.public.trips
LEFT JOIN tms.public.WAYBILL_INFO wi ON wi.TRIP_ID = trips.TRIP_ID
LEFT JOIN mticketing.public.reserved_ticket rt
    ON rt.TRIP_ID = trips.TRIP_ID
    AND rt.status ILIKE '%%SYSTEM%%'
WHERE
    date(TO_TIMESTAMP(trip_scheduled_start/1000) + INTERVAL '330 minutes')
        BETWEEN %(start_date)s AND %(end_date)s
    AND trip_status = 'CANCELLED'
    AND date(trips.last_updated_at) = date(TO_TIMESTAMP(trip_scheduled_start/1000) + INTERVAL '330 minutes')
GROUP BY 1,2,3,4,5,6
ORDER BY 1 DESC, 2, 4
"""

# Query 2: Total trips per route for the same date range (only for routes that have cancellations)
TOTAL_TRIPS_QUERY = """
SELECT
    trips.ROUTE_ID,
    COUNT(DISTINCT trips.TRIP_ID) AS total_trips
FROM tms.public.trips
WHERE
    date(TO_TIMESTAMP(trip_scheduled_start/1000) + INTERVAL '330 minutes')
        BETWEEN %(start_date)s AND %(end_date)s
    AND trips.ROUTE_ID IN ({route_ids_placeholder})
GROUP BY 1
"""
