"""
Ad-hoc: Find customers with bookings on routes going Non-Ops (Shortage).
Routes from Vatsal's email (2026-04-05), non-ops for ~15 days.

Affected slots:
  Roster 36:  Thane-Andheri (Exp)                        08:30
  Roster 38:  Kharghar-BKC                               09:00
  Roster 60:  Kharghar-BKC (Exp)                         07:05
  Roster 65:  Nerul-Colaba via MTHL                      08:00
  Roster 103: Thane Hiranandani via Kolshet - BKC (Exp)  08:00
  Roster 107: Thane-Andheri (Exp)                        07:18
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from db import run_query

# Route IDs from route_categories.csv matched to the email route names
# Each entry: (route_id, route_name, slot_time)
AFFECTED_SLOTS = [
    # Thane-Andheri (Exp) — 08:30
    ('DLQXsIKT', 'Thane-Andheri (Express)', '08:30'),
    # Thane-Andheri (Exp) — 07:18
    ('DLQXsIKT', 'Thane-Andheri (Express)', '07:18'),
    # Thane-Andheri regular also covers Exp trips sometimes
    ('cwlcgbmt', 'Thane-Andheri', '08:30'),
    ('cwlcgbmt', 'Thane-Andheri', '07:18'),
    # Kharghar-BKC — 09:00
    ('lsPtHLkJ', 'Kharghar-BKC', '09:00'),
    # Kharghar-BKC (Exp) — 07:05
    ('UfOgtydC', 'Kharghar-BKC (Exp)', '07:05'),
    # Nerul-Colaba via MTHL — 08:00 (both directions)
    ('ChjScBPC', 'Nerul-Colaba', '08:00'),
    ('rjWmFiMt', 'Colaba-Nerul', '08:00'),
    # Thane Hiranandani via Kolshet - BKC (Exp) — 08:00 (both directions)
    ('uwUdjJSN', 'Thane - BKC (Via Hiranandani)', '08:00'),
    ('rJtdYbVq', 'BKC - Thane (Via Hiranandani)', '08:00'),
]

route_ids = list(set(r[0] for r in AFFECTED_SLOTS))
route_ids_str = ",".join(f"'{r}'" for r in route_ids)

# Build slot filter: (route_id, slot_hour, slot_minute)
slot_filters = []
for rid, _, slot in AFFECTED_SLOTS:
    h, m = slot.split(':')
    slot_filters.append(f"(ts.route_id = '{rid}' AND ts.slot_hour = {int(h)} AND ts.slot_minute = {int(m)})")
slot_filter_sql = " OR ".join(slot_filters)

QUERY = f"""
WITH trip_raw AS (
    SELECT
        t.trip_id,
        t.route_id,
        DATEADD(MS, t.trip_scheduled_start, '1970-01-01') + INTERVAL '330MIN' AS ist_start
    FROM tms.public.trips t
    WHERE t.route_id IN ({route_ids_str})
      AND DATE(DATEADD(MS, t.trip_scheduled_start, '1970-01-01') + INTERVAL '330MIN')
          BETWEEN DATEADD('day', -7, CURRENT_DATE()) AND CURRENT_DATE()
),
trip_slots AS (
    SELECT
        trip_id,
        route_id,
        DATE(ist_start) AS trip_date,
        HOUR(ist_start) AS slot_hour,
        MINUTE(ist_start) AS slot_minute,
        TO_CHAR(ist_start, 'HH24:MI') AS slot
    FROM trip_raw
)
SELECT
    rt.user_id AS phone,
    rt.device_id,
    ts.route_id,
    CASE ts.route_id
        WHEN 'DLQXsIKT' THEN 'Thane-Andheri (Express)'
        WHEN 'cwlcgbmt' THEN 'Thane-Andheri'
        WHEN 'lsPtHLkJ' THEN 'Kharghar-BKC'
        WHEN 'UfOgtydC' THEN 'Kharghar-BKC (Exp)'
        WHEN 'ChjScBPC' THEN 'Nerul-Colaba'
        WHEN 'rjWmFiMt' THEN 'Colaba-Nerul'
        WHEN 'uwUdjJSN' THEN 'Thane-BKC (Via Hiranandani)'
        WHEN 'rJtdYbVq' THEN 'BKC-Thane (Via Hiranandani)'
    END AS route_name,
    ts.slot,
    ts.trip_date,
    ts.trip_id,
    rt.status AS booking_status,
    rt.passenger_count,
    rt.booking_mode
FROM trip_slots ts
JOIN mticketing.public.reserved_ticket rt ON rt.trip_id = ts.trip_id
WHERE rt.status IN ('SUCCESS', 'USER_CANCELLED', 'SYSTEM_CANCELLATION', 'SYSTEM_RESCHEDULED')
  AND ({slot_filter_sql})
ORDER BY rt.user_id, ts.trip_date, ts.slot
"""

if __name__ == "__main__":
    print("Querying Snowflake for affected customers...")
    print(f"Routes: {route_ids}")
    print(f"Date range: last 7 days\n")

    df = run_query(QUERY, query_tag="adhoc-nonops-customers")

    print(f"Total bookings found: {len(df)}")
    if len(df) == 0:
        print("No bookings found on these slots in the last 7 days.")
        sys.exit(0)

    # Unique customers
    unique_phones = df['PHONE'].nunique()
    print(f"Unique customers (phones): {unique_phones}\n")

    # Summary by route + slot
    summary = df.groupby(['ROUTE_ID', 'SLOT']).agg(
        bookings=('PHONE', 'count'),
        unique_customers=('PHONE', 'nunique')
    ).reset_index()
    print("=== Bookings by Route + Slot ===")
    print(summary.to_string(index=False))
    print()

    # Customers with more than 1 ride (pass users / repeat riders)
    repeat = df[df['BOOKING_STATUS'] == 'SUCCESS'].groupby('PHONE').size().reset_index(name='ride_count')
    repeat = repeat[repeat['ride_count'] > 1].sort_values('ride_count', ascending=False)
    print(f"=== Customers with >1 successful ride: {len(repeat)} ===")
    print(repeat.head(20).to_string(index=False))

    # Export full list
    output_path = os.path.join(os.path.dirname(__file__), '..', 'nonops_affected_customers.csv')
    df.to_csv(output_path, index=False)
    print(f"\nFull data exported to: {output_path}")

    # Export unique phone list for comms
    phones_path = os.path.join(os.path.dirname(__file__), '..', 'nonops_phone_list.csv')
    phone_list = df[df['BOOKING_STATUS'] == 'SUCCESS'][['PHONE']].drop_duplicates()
    phone_list.to_csv(phones_path, index=False)
    print(f"Phone list for comms ({len(phone_list)} numbers): {phones_path}")
