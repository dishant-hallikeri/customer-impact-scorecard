"""
Ad-hoc: Routewise monthly SSK for the last 3 months, broken down by route_number.
"""

import sys
import os
import pandas as pd
sys.path.insert(0, os.path.dirname(__file__))

from db import run_query

# Load route mapping from CSV
routes_csv = os.path.join(os.path.dirname(__file__), '..', 'route_categories.csv')
routes_df = pd.read_csv(routes_csv)
route_ids = routes_df['ROUTE_ID'].tolist()
route_ids_str = ",".join(f"'{r}'" for r in route_ids)

# Map route_id -> route_number and route_name
route_map = routes_df.set_index('ROUTE_ID')[['ROUTE_NUMBER', 'ROUTE_NAME']].to_dict('index')

QUERY = f"""
WITH stop_distances AS (
    SELECT ROUTE_ID, STOP_ID, CUMULATIVE_STOP_DISTANCE
    FROM (
        SELECT ROUTE_ID, STOP_ID, CUMULATIVE_STOP_DISTANCE,
            ROW_NUMBER() OVER (PARTITION BY ROUTE_ID, STOP_ID ORDER BY audited_at DESC) AS rn
        FROM analytics.PUBLIC.routes_stop_details_audit
        WHERE ROUTE_ID IN ({route_ids_str})
    ) sub
    WHERE rn = 1
),
route_lengths AS (
    SELECT
        ROUTE_ID,
        ROUND((MAX(CUMULATIVE_STOP_DISTANCE) - MIN(CUMULATIVE_STOP_DISTANCE)) / 1000.0, 2) AS route_length_km
    FROM stop_distances
    GROUP BY 1
),
trip_level AS (
    SELECT
        t.route_id,
        t.trip_id,
        DATE_TRUNC('month', DATE(DATEADD(MS, t.trip_scheduled_start, '1970-01-01') + INTERVAL '330MIN')) AS month,
        COALESCE(SUM(CASE WHEN rt.status = 'SUCCESS' THEN
            rt.passenger_count * COALESCE(
                ROUND((drop_d.CUMULATIVE_STOP_DISTANCE - pickup_d.CUMULATIVE_STOP_DISTANCE) / 1000.0, 2), 0)
        END), 0) AS trip_ssk,
        t.MAX_VEHICLE_CAPACITY * COALESCE(rl.route_length_km, 0) AS trip_ask,
        COUNT(DISTINCT CASE WHEN rt.status = 'SUCCESS' THEN rt.booking_id END) AS trip_bookings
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
        BETWEEN DATEADD('month', -3, DATE_TRUNC('month', CURRENT_DATE())) AND CURRENT_DATE()
    AND t.trip_status = 'COMPLETED'
    AND t.route_id IN ({route_ids_str})
    GROUP BY t.route_id, t.trip_id, month, t.MAX_VEHICLE_CAPACITY, rl.route_length_km
)
SELECT
    route_id,
    month,
    ROUND(SUM(trip_ssk), 2) AS ssk,
    ROUND(SUM(trip_ask), 2) AS ask,
    CASE WHEN SUM(trip_ask) > 0 THEN ROUND(SUM(trip_ssk) / SUM(trip_ask) * 100, 2) ELSE 0 END AS ssk_pct,
    COUNT(DISTINCT trip_id) AS trips,
    SUM(trip_bookings) AS successful_bookings
FROM trip_level
GROUP BY route_id, month
ORDER BY route_id, month
"""

if __name__ == "__main__":
    print("Querying Snowflake for routewise monthly SSK (last 3 months)...")
    df = run_query(QUERY, query_tag="adhoc-monthly-ssk")

    # Add route_number and route_name from CSV
    df['ROUTE_NUMBER'] = df['ROUTE_ID'].map(lambda x: route_map.get(x, {}).get('ROUTE_NUMBER', x))
    df['ROUTE_NAME'] = df['ROUTE_ID'].map(lambda x: route_map.get(x, {}).get('ROUTE_NAME', x))

    # Reorder columns
    df = df[['ROUTE_NUMBER', 'ROUTE_NAME', 'ROUTE_ID', 'MONTH', 'SSK', 'ASK', 'SSK_PCT', 'TRIPS', 'SUCCESSFUL_BOOKINGS']]
    df = df.sort_values(['ROUTE_NUMBER', 'MONTH'])

    print(f"\nTotal rows: {len(df)}")
    print(f"Routes with data: {df['ROUTE_NUMBER'].nunique()}")
    print(f"Months: {sorted(df['MONTH'].unique())}\n")

    # Print summary
    pivot = df.pivot_table(index=['ROUTE_NUMBER', 'ROUTE_NAME'], columns='MONTH', values='SSK_PCT', aggfunc='mean').fillna(0)
    print("=== SSK% by Route Number (Monthly) ===")
    print(pivot.to_string())

    # Export
    output_path = os.path.join(os.path.dirname(__file__), '..', 'monthly_ssk_by_route.csv')
    df.to_csv(output_path, index=False)
    print(f"\nExported to: {output_path}")
