# ── Identity Resolution ──
# Links users across phone numbers by finding shared device_ids
# between passtable and reserved_ticket. Single-hop: if phone A and
# phone B appear on the same device, they share a canonical_user_id.
IDENTITY_GRAPH_CTE = """
identity_pairs AS (
    SELECT DISTINCT userid AS user_id, deviceid AS device_id
    FROM mticketing.public.passtable
    WHERE deviceid IS NOT NULL AND deviceid != ''

    UNION

    SELECT DISTINCT user_id, device_id
    FROM mticketing.public.reserved_ticket
    WHERE device_id IS NOT NULL AND device_id != ''
),
-- For each device, find the canonical (smallest) user_id
device_canonical AS (
    SELECT device_id, MIN(user_id) AS canonical_user_id
    FROM identity_pairs
    GROUP BY device_id
),
-- Map every user_id to its canonical via shared devices
identity_map AS (
    SELECT
        ip.user_id,
        MIN(dc.canonical_user_id) AS canonical_user_id
    FROM identity_pairs ip
    JOIN device_canonical dc ON ip.device_id = dc.device_id
    GROUP BY ip.user_id
)
"""

# ── Pass Apportionment ──
# Classifies passes as unlimited/limited, computes effective end date,
# and calculates apportioned daily revenue.
PASS_APPORTIONMENT_CTE = """
pass_rides AS (
    SELECT
        p.passid,
        p.userid,
        p.fare,
        p.starttime,
        p.expirytime,
        (PARSE_JSON(p.meta):config:numOfTrips)::INT AS num_of_trips,
        CASE WHEN (PARSE_JSON(p.meta):config:numOfTrips)::INT >= 60 THEN 'unlimited' ELSE 'limited' END AS pass_type,
        CASE
            WHEN (PARSE_JSON(p.meta):config:numOfTrips)::INT >= 60
                THEN COALESCE(JSON_EXTRACT_PATH_TEXT(p.displayprops, 'productName'), 'Unknown')
            ELSE CONCAT(
                COALESCE(JSON_EXTRACT_PATH_TEXT(p.displayprops, 'productName'), 'Unknown'),
                ' | ',
                COALESCE((PARSE_JSON(p.meta):config:numOfTrips)::VARCHAR, '?'),
                ' trips'
            )
        END AS pass_name,
        COUNT(DISTINCT prr.booking_id) AS rides_taken,
        MIN(DATE(rt.created_at)) AS first_ride_date,
        MAX(DATE(rt.created_at)) AS last_ride_date
    FROM mticketing.public.passtable p
    LEFT JOIN mticketing.public.pass_reserved_ride prr ON p.passid = prr.pass_id
    LEFT JOIN mticketing.public.reserved_ticket rt
        ON prr.booking_id = rt.booking_id
        AND (rt.status = 'SUCCESS' OR (rt.status = 'USER_CANCELLED' AND rt.REFUND_STATUS = 'NOT_ALLOWED'))
    WHERE p.status ILIKE 'SUCCESS'
      AND p.agency ILIKE 'CHALO BUS MUMBAI'
    GROUP BY p.passid, p.userid, p.fare, p.starttime, p.expirytime, p.meta, p.displayprops
),
pass_apportioned AS (
    SELECT
        pr.*,
        im.canonical_user_id,
        -- Effective end date logic
        CASE
            -- Unlimited: full validity
            WHEN pr.pass_type = 'unlimited' THEN DATE(pr.expirytime)
            -- Limited, all rides used: last ride date
            WHEN pr.pass_type = 'limited' AND pr.rides_taken >= pr.num_of_trips THEN pr.last_ride_date
            -- Limited, rides remaining: extrapolate
            WHEN pr.pass_type = 'limited' AND pr.rides_taken > 1 THEN
                LEAST(
                    DATEADD('day',
                        CEIL(
                            (pr.num_of_trips - pr.rides_taken)
                            * DATEDIFF('day', pr.first_ride_date, pr.last_ride_date)
                            / NULLIF(pr.rides_taken - 1, 0)
                        )::INT,
                        pr.last_ride_date
                    ),
                    DATE(pr.expirytime)
                )
            -- Limited, 0 or 1 ride: use full validity
            ELSE DATE(pr.expirytime)
        END AS effective_end_date,
        -- Apportioned daily revenue
        CASE
            WHEN DATEDIFF('day', DATE(pr.starttime), effective_end_date) > 0
            THEN ROUND(pr.fare / DATEDIFF('day', DATE(pr.starttime), effective_end_date), 2)
            ELSE pr.fare
        END AS daily_rate
    FROM pass_rides pr
    LEFT JOIN identity_map im ON pr.userid = im.user_id
)
"""

# ── Lifecycle Sequence ──
# Per canonical user, orders passes and classifies each from both
# the expiry side (retained/awaiting/churned) and purchase side
# (new/retained/reactivated). Uses 14-day awaiting window.
LIFECYCLE_SEQUENCE_CTE = """
pass_sequence AS (
    SELECT
        pa.*,
        ROW_NUMBER() OVER (PARTITION BY pa.canonical_user_id ORDER BY pa.starttime) AS pass_seq,
        -- Forward-looking (for expired passes view)
        LEAD(pa.passid) OVER (PARTITION BY pa.canonical_user_id ORDER BY pa.starttime) AS next_passid,
        LEAD(pa.pass_name) OVER (PARTITION BY pa.canonical_user_id ORDER BY pa.starttime) AS next_pass_name,
        LEAD(pa.pass_type) OVER (PARTITION BY pa.canonical_user_id ORDER BY pa.starttime) AS next_pass_type,
        LEAD(pa.daily_rate) OVER (PARTITION BY pa.canonical_user_id ORDER BY pa.starttime) AS next_daily_rate,
        LEAD(pa.fare) OVER (PARTITION BY pa.canonical_user_id ORDER BY pa.starttime) AS next_fare,
        LEAD(DATE(pa.starttime)) OVER (PARTITION BY pa.canonical_user_id ORDER BY pa.starttime) AS next_start_date,
        -- Backward-looking (for purchased passes view)
        LAG(pa.passid) OVER (PARTITION BY pa.canonical_user_id ORDER BY pa.starttime) AS prev_passid,
        LAG(pa.pass_name) OVER (PARTITION BY pa.canonical_user_id ORDER BY pa.starttime) AS prev_pass_name,
        LAG(pa.pass_type) OVER (PARTITION BY pa.canonical_user_id ORDER BY pa.starttime) AS prev_pass_type,
        LAG(pa.daily_rate) OVER (PARTITION BY pa.canonical_user_id ORDER BY pa.starttime) AS prev_daily_rate,
        LAG(pa.fare) OVER (PARTITION BY pa.canonical_user_id ORDER BY pa.starttime) AS prev_fare,
        LAG(pa.effective_end_date) OVER (PARTITION BY pa.canonical_user_id ORDER BY pa.starttime) AS prev_effective_end_date,
        -- Gaps (using effective_end_date, not expirytime)
        DATEDIFF('day', pa.effective_end_date,
            LEAD(DATE(pa.starttime)) OVER (PARTITION BY pa.canonical_user_id ORDER BY pa.starttime)
        ) AS gap_to_next,
        DATEDIFF('day',
            LAG(pa.effective_end_date) OVER (PARTITION BY pa.canonical_user_id ORDER BY pa.starttime),
            DATE(pa.starttime)
        ) AS gap_from_prev
    FROM pass_apportioned pa
),
lifecycle_classified AS (
    SELECT
        ps.*,
        -- Expiry-side lifecycle status
        CASE
            WHEN ps.next_passid IS NOT NULL AND ps.gap_to_next <= 14 THEN 'retained'
            WHEN ps.next_passid IS NOT NULL AND ps.gap_to_next > 14 THEN 'churned_then_reactivated'
            WHEN ps.next_passid IS NULL AND DATEDIFF('day', ps.effective_end_date, CURRENT_DATE()) <= 14 THEN 'awaiting'
            ELSE 'churned'
        END AS expiry_lifecycle,
        -- Purchase-side lifecycle status
        CASE
            WHEN ps.pass_seq = 1 THEN 'new'
            WHEN ps.gap_from_prev <= 14 THEN 'retained'
            ELSE 'reactivated'
        END AS purchase_lifecycle,
        -- Transition sub-type (for retained passes only)
        CASE
            WHEN ps.next_passid IS NOT NULL AND ps.gap_to_next <= 14 THEN
                CASE
                    WHEN ps.next_daily_rate > ps.daily_rate THEN 'upgrade'
                    WHEN ps.next_daily_rate < ps.daily_rate THEN 'downgrade'
                    ELSE 'same'
                END
            ELSE NULL
        END AS retained_transition_type
    FROM pass_sequence ps
)
"""

# ── Shared user_phones CTE fragment ──
USER_PHONES_CTE = """
user_phones AS (
    SELECT canonical_user_id, LISTAGG(DISTINCT user_id, ',') WITHIN GROUP (ORDER BY user_id) AS linked_phones
    FROM identity_map
    GROUP BY canonical_user_id
)
"""

# ══════════════════════════════════════════════════
# Section 1: Expired Passes
# ══════════════════════════════════════════════════

EXPIRED_SUMMARY_QUERY = f"""
WITH
{IDENTITY_GRAPH_CTE},
{PASS_APPORTIONMENT_CTE},
{LIFECYCLE_SEQUENCE_CTE}
SELECT
    pass_type,
    expiry_lifecycle,
    retained_transition_type,
    next_pass_type,
    COUNT(DISTINCT passid) AS pass_count,
    COUNT(DISTINCT canonical_user_id) AS user_count,
    ROUND(AVG(daily_rate), 2) AS avg_daily_rate,
    ROUND(AVG(next_daily_rate), 2) AS avg_next_daily_rate,
    ROUND(AVG(CASE WHEN next_daily_rate IS NOT NULL THEN next_daily_rate - daily_rate END), 2) AS avg_rate_change,
    ROUND(AVG(gap_to_next), 1) AS avg_gap_to_next,
    ROUND(AVG(fare), 2) AS avg_fare
FROM lifecycle_classified
WHERE effective_end_date BETWEEN %(start_date)s AND %(end_date)s
GROUP BY pass_type, expiry_lifecycle, retained_transition_type, next_pass_type
ORDER BY pass_type, expiry_lifecycle
"""

EXPIRED_USERS_QUERY = f"""
WITH
{IDENTITY_GRAPH_CTE},
{PASS_APPORTIONMENT_CTE},
{LIFECYCLE_SEQUENCE_CTE},
{USER_PHONES_CTE}
SELECT
    lc.canonical_user_id,
    up.linked_phones,
    lc.passid,
    lc.pass_name,
    lc.pass_type,
    lc.daily_rate,
    lc.fare,
    DATE(lc.starttime) AS start_date,
    DATE(lc.expirytime) AS expiry_date,
    lc.effective_end_date,
    lc.rides_taken,
    lc.num_of_trips,
    lc.expiry_lifecycle,
    lc.retained_transition_type,
    lc.next_pass_name,
    lc.next_pass_type,
    lc.next_daily_rate,
    lc.next_fare,
    lc.next_start_date,
    lc.gap_to_next
FROM lifecycle_classified lc
LEFT JOIN user_phones up ON lc.canonical_user_id = up.canonical_user_id
WHERE lc.effective_end_date BETWEEN %(start_date)s AND %(end_date)s
"""

EXPIRED_TRANSITION_DRILLDOWN_QUERY = f"""
WITH
{IDENTITY_GRAPH_CTE},
{PASS_APPORTIONMENT_CTE},
{LIFECYCLE_SEQUENCE_CTE}
SELECT
    lc.pass_name,
    lc.next_pass_name,
    lc.pass_type,
    lc.next_pass_type,
    lc.retained_transition_type,
    COUNT(DISTINCT lc.passid) AS count,
    ROUND(AVG(lc.fare), 2) AS avg_prev_fare,
    ROUND(AVG(lc.next_fare), 2) AS avg_next_fare,
    ROUND(AVG(lc.daily_rate), 2) AS avg_prev_daily_rate,
    ROUND(AVG(lc.next_daily_rate), 2) AS avg_next_daily_rate,
    ROUND(AVG(lc.next_daily_rate - lc.daily_rate), 2) AS avg_rate_change,
    ROUND(AVG(DATEDIFF('day', DATE(lc.starttime), lc.effective_end_date)), 1) AS avg_validity_days,
    ROUND(AVG(lc.num_of_trips), 1) AS avg_num_trips,
    ROUND(AVG(lc.rides_taken), 1) AS avg_rides_taken
FROM lifecycle_classified lc
WHERE lc.effective_end_date BETWEEN %(start_date)s AND %(end_date)s
  AND lc.expiry_lifecycle = 'retained'
  AND lc.pass_type = %(from_type)s
  AND lc.retained_transition_type = %(transition)s
GROUP BY 1, 2, 3, 4, 5
ORDER BY count DESC
"""

# ══════════════════════════════════════════════════
# Section 2: Purchased Passes
# ══════════════════════════════════════════════════

PURCHASED_SUMMARY_QUERY = f"""
WITH
{IDENTITY_GRAPH_CTE},
{PASS_APPORTIONMENT_CTE},
{LIFECYCLE_SEQUENCE_CTE}
SELECT
    pass_type,
    purchase_lifecycle,
    COUNT(DISTINCT passid) AS pass_count,
    COUNT(DISTINCT canonical_user_id) AS user_count,
    ROUND(AVG(daily_rate), 2) AS avg_daily_rate,
    ROUND(AVG(fare), 2) AS avg_fare,
    ROUND(AVG(gap_from_prev), 1) AS avg_gap_from_prev
FROM lifecycle_classified
WHERE DATE(starttime) BETWEEN %(start_date)s AND %(end_date)s
GROUP BY pass_type, purchase_lifecycle
ORDER BY pass_type, purchase_lifecycle
"""

PURCHASED_USERS_QUERY = f"""
WITH
{IDENTITY_GRAPH_CTE},
{PASS_APPORTIONMENT_CTE},
{LIFECYCLE_SEQUENCE_CTE},
{USER_PHONES_CTE}
SELECT
    lc.canonical_user_id,
    up.linked_phones,
    lc.passid,
    lc.pass_name,
    lc.pass_type,
    lc.daily_rate,
    lc.fare,
    DATE(lc.starttime) AS start_date,
    DATE(lc.expirytime) AS expiry_date,
    lc.effective_end_date,
    lc.rides_taken,
    lc.num_of_trips,
    lc.purchase_lifecycle,
    lc.prev_pass_name,
    lc.prev_pass_type,
    lc.prev_daily_rate,
    lc.prev_fare,
    lc.prev_effective_end_date,
    lc.gap_from_prev
FROM lifecycle_classified lc
LEFT JOIN user_phones up ON lc.canonical_user_id = up.canonical_user_id
WHERE DATE(lc.starttime) BETWEEN %(start_date)s AND %(end_date)s
"""

# ══════════════════════════════════════════════════
# Section 3: Potential Purchases (awaiting users)
# ══════════════════════════════════════════════════

POTENTIAL_PURCHASES_QUERY = f"""
WITH
{IDENTITY_GRAPH_CTE},
{PASS_APPORTIONMENT_CTE},
{LIFECYCLE_SEQUENCE_CTE},
{USER_PHONES_CTE}
SELECT
    lc.canonical_user_id,
    up.linked_phones,
    lc.passid,
    lc.pass_name,
    lc.pass_type,
    lc.daily_rate,
    lc.fare,
    DATE(lc.starttime) AS start_date,
    DATE(lc.expirytime) AS expiry_date,
    lc.effective_end_date,
    lc.rides_taken,
    lc.num_of_trips,
    DATEDIFF('day', lc.effective_end_date, CURRENT_DATE()) AS days_since_expiry,
    14 - DATEDIFF('day', lc.effective_end_date, CURRENT_DATE()) AS days_remaining
FROM lifecycle_classified lc
LEFT JOIN user_phones up ON lc.canonical_user_id = up.canonical_user_id
WHERE lc.expiry_lifecycle = 'awaiting'
  AND lc.effective_end_date BETWEEN %(start_date)s AND %(end_date)s
ORDER BY days_remaining ASC
"""
