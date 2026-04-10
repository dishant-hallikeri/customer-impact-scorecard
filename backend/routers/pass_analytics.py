from fastapi import APIRouter, Query
from typing import Optional
from db import run_query
from queries.pass_analytics import (
    EXPIRED_SUMMARY_QUERY, EXPIRED_USERS_QUERY, EXPIRED_TRANSITION_DRILLDOWN_QUERY,
    PURCHASED_SUMMARY_QUERY, PURCHASED_USERS_QUERY,
    POTENTIAL_PURCHASES_QUERY,
    IDENTITY_GRAPH_CTE, PASS_APPORTIONMENT_CTE,
)

router = APIRouter(prefix="/api/pass-analytics", tags=["Pass Analytics"])


# ══════════════════════════════════════════════════
# Section 1: Expired Passes
# ══════════════════════════════════════════════════

@router.get("/expired/summary")
def get_expired_summary(
    start_date: str = Query(..., description="Start date (YYYY-MM-DD) for effective_end_date range"),
    end_date: str = Query(..., description="End date (YYYY-MM-DD) for effective_end_date range"),
):
    df = run_query(EXPIRED_SUMMARY_QUERY, {
        "start_date": start_date,
        "end_date": end_date,
    }, query_tag="expired-summary")

    if df.empty:
        return {"summary": {}, "by_pass_type": [], "transitions": []}

    df.columns = [c.lower() for c in df.columns]

    total_passes = int(df["pass_count"].sum())

    # Lifecycle counts
    lifecycle_counts = {}
    for lc in ["retained", "churned_then_reactivated", "awaiting", "churned"]:
        lc_df = df[df["expiry_lifecycle"] == lc]
        count = int(lc_df["pass_count"].sum()) if not lc_df.empty else 0
        lifecycle_counts[lc] = count

    # Merge churned_then_reactivated into a display-friendly structure
    retained_count = lifecycle_counts["retained"]
    awaiting_count = lifecycle_counts["awaiting"]
    churned_count = lifecycle_counts["churned"] + lifecycle_counts["churned_then_reactivated"]

    summary = {
        "total_expired": total_passes,
        "retained": {
            "count": retained_count,
            "pct": round(retained_count / total_passes * 100, 1) if total_passes > 0 else 0,
        },
        "awaiting": {
            "count": awaiting_count,
            "pct": round(awaiting_count / total_passes * 100, 1) if total_passes > 0 else 0,
        },
        "churned": {
            "count": churned_count,
            "pct": round(churned_count / total_passes * 100, 1) if total_passes > 0 else 0,
        },
        "avg_daily_rate": round(float(df["avg_daily_rate"].mean()), 2) if not df.empty else 0,
    }

    # By pass type
    by_type_list = []
    for pass_type in df["pass_type"].unique():
        type_df = df[df["pass_type"] == pass_type]
        type_total = int(type_df["pass_count"].sum())
        type_retained = int(type_df[type_df["expiry_lifecycle"] == "retained"]["pass_count"].sum())
        type_awaiting = int(type_df[type_df["expiry_lifecycle"] == "awaiting"]["pass_count"].sum())
        type_churned = type_total - type_retained - type_awaiting
        by_type_list.append({
            "pass_type": pass_type,
            "total": type_total,
            "retained": type_retained,
            "awaiting": type_awaiting,
            "churned": type_churned,
            "avg_daily_rate": round(float(type_df["avg_daily_rate"].mean()), 2),
        })

    # Transitions (only for retained passes)
    transitions_df = df[
        (df["expiry_lifecycle"] == "retained") &
        (df["retained_transition_type"].notna()) &
        (df["next_pass_type"].notna())
    ]
    transitions = []
    for _, row in transitions_df.iterrows():
        transitions.append({
            "from_type": row["pass_type"],
            "to_type": row["next_pass_type"],
            "transition": row["retained_transition_type"],
            "count": int(row["pass_count"]),
            "avg_rate_change": float(row["avg_rate_change"]) if row["avg_rate_change"] is not None else 0,
        })

    return {
        "summary": summary,
        "by_pass_type": by_type_list,
        "transitions": transitions,
    }


@router.get("/expired/users")
def get_expired_users(
    start_date: str = Query(..., description="Start date (YYYY-MM-DD) for effective_end_date range"),
    end_date: str = Query(..., description="End date (YYYY-MM-DD) for effective_end_date range"),
    pass_type: Optional[str] = Query(None, description="Filter by pass type: unlimited or limited"),
    lifecycle: Optional[str] = Query(None, description="Filter: retained, awaiting, churned, churned_then_reactivated"),
    transition_type: Optional[str] = Query(None, description="Filter retained transition: upgrade, downgrade, same"),
    limit: int = Query(200, description="Max rows"),
    offset: int = Query(0, description="Offset for pagination"),
):
    filters = []
    if pass_type:
        filters.append("AND lc.pass_type = %(pass_type)s")
    if lifecycle:
        filters.append("AND lc.expiry_lifecycle = %(lifecycle)s")
    if transition_type:
        filters.append("AND lc.retained_transition_type = %(transition_type)s")

    filter_clause = "\n".join(filters)

    query = EXPIRED_USERS_QUERY + f"""
    {filter_clause}
    ORDER BY lc.daily_rate DESC
    LIMIT %(limit)s OFFSET %(offset)s
    """

    params = {
        "start_date": start_date,
        "end_date": end_date,
        "limit": limit,
        "offset": offset,
    }
    if pass_type:
        params["pass_type"] = pass_type
    if lifecycle:
        params["lifecycle"] = lifecycle
    if transition_type:
        params["transition_type"] = transition_type

    df = run_query(query, params, query_tag="expired-users")

    if df.empty:
        return {"users": []}

    df.columns = [c.lower() for c in df.columns]

    users = []
    for _, row in df.iterrows():
        users.append({
            "canonical_user_id": str(row["canonical_user_id"]),
            "linked_phones": str(row["linked_phones"]).split(",") if row["linked_phones"] else [],
            "passid": str(row["passid"]),
            "pass_name": row["pass_name"],
            "pass_type": row["pass_type"],
            "daily_rate": float(row["daily_rate"]) if row["daily_rate"] is not None else None,
            "fare": float(row["fare"]) if row["fare"] is not None else None,
            "start_date": str(row["start_date"]),
            "expiry_date": str(row["expiry_date"]),
            "effective_end_date": str(row["effective_end_date"]),
            "rides_taken": int(row["rides_taken"]) if row["rides_taken"] is not None else 0,
            "num_of_trips": int(row["num_of_trips"]) if row["num_of_trips"] is not None else None,
            "expiry_lifecycle": row["expiry_lifecycle"],
            "retained_transition_type": row["retained_transition_type"] if row["retained_transition_type"] is not None else None,
            "next_pass_name": row["next_pass_name"] if row["next_pass_name"] is not None else None,
            "next_pass_type": row["next_pass_type"] if row["next_pass_type"] is not None else None,
            "next_daily_rate": float(row["next_daily_rate"]) if row["next_daily_rate"] is not None else None,
            "next_fare": float(row["next_fare"]) if row["next_fare"] is not None else None,
            "next_start_date": str(row["next_start_date"]) if row["next_start_date"] is not None else None,
            "gap_to_next": int(row["gap_to_next"]) if row["gap_to_next"] is not None else None,
        })

    return {"users": users}


@router.get("/expired/transition-drilldown")
def get_expired_transition_drilldown(
    start_date: str = Query(...),
    end_date: str = Query(...),
    from_type: str = Query(..., description="Pass type: unlimited or limited"),
    transition: str = Query(..., description="Transition: upgrade, downgrade, same"),
    to_type: str = Query(None, description="Next pass type filter"),
):
    params = {
        "start_date": start_date,
        "end_date": end_date,
        "from_type": from_type,
        "transition": transition,
    }

    query = EXPIRED_TRANSITION_DRILLDOWN_QUERY
    if to_type:
        query = query.replace(
            "AND lc.retained_transition_type = %(transition)s",
            "AND lc.retained_transition_type = %(transition)s\n  AND lc.next_pass_type = %(to_type)s"
        )
        params["to_type"] = to_type

    df = run_query(query, params, query_tag="expired-transition-drilldown")

    if df.empty:
        return {"rows": []}

    df.columns = [c.lower() for c in df.columns]

    rows = []
    for _, row in df.iterrows():
        rows.append({
            "pass_name": row["pass_name"],
            "next_pass_name": row["next_pass_name"] if row["next_pass_name"] is not None else None,
            "pass_type": row["pass_type"],
            "next_pass_type": row["next_pass_type"] if row["next_pass_type"] is not None else None,
            "transition": row["retained_transition_type"],
            "count": int(row["count"]),
            "avg_prev_fare": float(row["avg_prev_fare"]) if row["avg_prev_fare"] is not None else None,
            "avg_next_fare": float(row["avg_next_fare"]) if row["avg_next_fare"] is not None else None,
            "avg_prev_daily_rate": float(row["avg_prev_daily_rate"]) if row["avg_prev_daily_rate"] is not None else None,
            "avg_next_daily_rate": float(row["avg_next_daily_rate"]) if row["avg_next_daily_rate"] is not None else None,
            "avg_rate_change": float(row["avg_rate_change"]) if row["avg_rate_change"] is not None else None,
            "avg_validity_days": float(row["avg_validity_days"]) if row["avg_validity_days"] is not None else None,
            "avg_num_trips": float(row["avg_num_trips"]) if row["avg_num_trips"] is not None else None,
            "avg_rides_taken": float(row["avg_rides_taken"]) if row["avg_rides_taken"] is not None else None,
        })

    return {"rows": rows}


# ══════════════════════════════════════════════════
# Section 2: Purchased Passes
# ══════════════════════════════════════════════════

@router.get("/purchased/summary")
def get_purchased_summary(
    start_date: str = Query(..., description="Start date (YYYY-MM-DD) for purchase date range"),
    end_date: str = Query(..., description="End date (YYYY-MM-DD) for purchase date range"),
):
    df = run_query(PURCHASED_SUMMARY_QUERY, {
        "start_date": start_date,
        "end_date": end_date,
    }, query_tag="purchased-summary")

    if df.empty:
        return {"summary": {}, "by_pass_type": []}

    df.columns = [c.lower() for c in df.columns]

    total_passes = int(df["pass_count"].sum())

    lifecycle_counts = {}
    for lc in ["new", "retained", "reactivated"]:
        lc_df = df[df["purchase_lifecycle"] == lc]
        count = int(lc_df["pass_count"].sum()) if not lc_df.empty else 0
        lifecycle_counts[lc] = count

    summary = {
        "total_purchased": total_passes,
        "new": {
            "count": lifecycle_counts["new"],
            "pct": round(lifecycle_counts["new"] / total_passes * 100, 1) if total_passes > 0 else 0,
        },
        "retained": {
            "count": lifecycle_counts["retained"],
            "pct": round(lifecycle_counts["retained"] / total_passes * 100, 1) if total_passes > 0 else 0,
        },
        "reactivated": {
            "count": lifecycle_counts["reactivated"],
            "pct": round(lifecycle_counts["reactivated"] / total_passes * 100, 1) if total_passes > 0 else 0,
        },
        "avg_daily_rate": round(float(df["avg_daily_rate"].mean()), 2) if not df.empty else 0,
    }

    # By pass type
    by_type_list = []
    for pass_type in df["pass_type"].unique():
        type_df = df[df["pass_type"] == pass_type]
        type_total = int(type_df["pass_count"].sum())
        type_new = int(type_df[type_df["purchase_lifecycle"] == "new"]["pass_count"].sum())
        type_retained = int(type_df[type_df["purchase_lifecycle"] == "retained"]["pass_count"].sum())
        type_reactivated = type_total - type_new - type_retained
        by_type_list.append({
            "pass_type": pass_type,
            "total": type_total,
            "new": type_new,
            "retained": type_retained,
            "reactivated": type_reactivated,
            "avg_daily_rate": round(float(type_df["avg_daily_rate"].mean()), 2),
        })

    return {
        "summary": summary,
        "by_pass_type": by_type_list,
    }


@router.get("/purchased/users")
def get_purchased_users(
    start_date: str = Query(..., description="Start date (YYYY-MM-DD) for purchase date range"),
    end_date: str = Query(..., description="End date (YYYY-MM-DD) for purchase date range"),
    pass_type: Optional[str] = Query(None, description="Filter by pass type: unlimited or limited"),
    lifecycle: Optional[str] = Query(None, description="Filter: new, retained, reactivated"),
    limit: int = Query(200, description="Max rows"),
    offset: int = Query(0, description="Offset for pagination"),
):
    filters = []
    if pass_type:
        filters.append("AND lc.pass_type = %(pass_type)s")
    if lifecycle:
        filters.append("AND lc.purchase_lifecycle = %(lifecycle)s")

    filter_clause = "\n".join(filters)

    query = PURCHASED_USERS_QUERY + f"""
    {filter_clause}
    ORDER BY lc.daily_rate DESC
    LIMIT %(limit)s OFFSET %(offset)s
    """

    params = {
        "start_date": start_date,
        "end_date": end_date,
        "limit": limit,
        "offset": offset,
    }
    if pass_type:
        params["pass_type"] = pass_type
    if lifecycle:
        params["lifecycle"] = lifecycle

    df = run_query(query, params, query_tag="purchased-users")

    if df.empty:
        return {"users": []}

    df.columns = [c.lower() for c in df.columns]

    users = []
    for _, row in df.iterrows():
        users.append({
            "canonical_user_id": str(row["canonical_user_id"]),
            "linked_phones": str(row["linked_phones"]).split(",") if row["linked_phones"] else [],
            "passid": str(row["passid"]),
            "pass_name": row["pass_name"],
            "pass_type": row["pass_type"],
            "daily_rate": float(row["daily_rate"]) if row["daily_rate"] is not None else None,
            "fare": float(row["fare"]) if row["fare"] is not None else None,
            "start_date": str(row["start_date"]),
            "expiry_date": str(row["expiry_date"]),
            "effective_end_date": str(row["effective_end_date"]),
            "rides_taken": int(row["rides_taken"]) if row["rides_taken"] is not None else 0,
            "num_of_trips": int(row["num_of_trips"]) if row["num_of_trips"] is not None else None,
            "purchase_lifecycle": row["purchase_lifecycle"],
            "prev_pass_name": row["prev_pass_name"] if row["prev_pass_name"] is not None else None,
            "prev_pass_type": row["prev_pass_type"] if row["prev_pass_type"] is not None else None,
            "prev_daily_rate": float(row["prev_daily_rate"]) if row["prev_daily_rate"] is not None else None,
            "prev_fare": float(row["prev_fare"]) if row["prev_fare"] is not None else None,
            "prev_effective_end_date": str(row["prev_effective_end_date"]) if row["prev_effective_end_date"] is not None else None,
            "gap_from_prev": int(row["gap_from_prev"]) if row["gap_from_prev"] is not None else None,
        })

    return {"users": users}


# ══════════════════════════════════════════════════
# Section 3: Potential Purchases
# ══════════════════════════════════════════════════

@router.get("/potential")
def get_potential_purchases(
    expired_start_date: str = Query(..., description="Start of expired lookback window"),
    expired_end_date: str = Query(..., description="End of expired lookback window"),
):
    df = run_query(POTENTIAL_PURCHASES_QUERY, {
        "start_date": expired_start_date,
        "end_date": expired_end_date,
    }, query_tag="potential-purchases")

    if df.empty:
        return {"users": [], "total_count": 0}

    df.columns = [c.lower() for c in df.columns]

    users = []
    for _, row in df.iterrows():
        users.append({
            "canonical_user_id": str(row["canonical_user_id"]),
            "linked_phones": str(row["linked_phones"]).split(",") if row["linked_phones"] else [],
            "passid": str(row["passid"]),
            "pass_name": row["pass_name"],
            "pass_type": row["pass_type"],
            "daily_rate": float(row["daily_rate"]) if row["daily_rate"] is not None else None,
            "fare": float(row["fare"]) if row["fare"] is not None else None,
            "start_date": str(row["start_date"]),
            "expiry_date": str(row["expiry_date"]),
            "effective_end_date": str(row["effective_end_date"]),
            "rides_taken": int(row["rides_taken"]) if row["rides_taken"] is not None else 0,
            "num_of_trips": int(row["num_of_trips"]) if row["num_of_trips"] is not None else None,
            "days_since_expiry": int(row["days_since_expiry"]),
            "days_remaining": int(row["days_remaining"]),
        })

    return {"users": users, "total_count": len(users)}


# ══════════════════════════════════════════════════
# Debug
# ══════════════════════════════════════════════════

@router.get("/debug")
def get_pass_debug(
    start_date: str = Query(..., description="Start date (YYYY-MM-DD)"),
    end_date: str = Query(..., description="End date (YYYY-MM-DD)"),
):
    """Raw pass counts for debugging."""

    raw_count_query = """
    SELECT
        COUNT(*) AS total_passes,
        COUNT(DISTINCT userid) AS unique_userids,
        COUNT(DISTINCT passid) AS unique_passids
    FROM mticketing.public.passtable
    WHERE status ILIKE 'SUCCESS'
      AND agency ILIKE 'CHALO BUS MUMBAI'
      AND DATE(expirytime) BETWEEN %(start_date)s AND %(end_date)s
    """
    raw_df = run_query(raw_count_query, {"start_date": start_date, "end_date": end_date}, query_tag="debug-raw-count")
    raw_df.columns = [c.lower() for c in raw_df.columns]

    type_query = """
    SELECT
        CASE WHEN (PARSE_JSON(meta):config:numOfTrips)::INT >= 60 THEN 'unlimited' ELSE 'limited' END AS pass_type,
        COUNT(*) AS pass_count,
        COUNT(DISTINCT userid) AS unique_users
    FROM mticketing.public.passtable
    WHERE status ILIKE 'SUCCESS'
      AND agency ILIKE 'CHALO BUS MUMBAI'
      AND DATE(expirytime) BETWEEN %(start_date)s AND %(end_date)s
    GROUP BY 1
    """
    type_df = run_query(type_query, {"start_date": start_date, "end_date": end_date}, query_tag="debug-by-type")
    type_df.columns = [c.lower() for c in type_df.columns]

    sample_query = """
    SELECT
        (PARSE_JSON(meta):config:numOfTrips)::INT AS num_of_trips,
        COUNT(*) AS cnt
    FROM mticketing.public.passtable
    WHERE status ILIKE 'SUCCESS'
      AND agency ILIKE 'CHALO BUS MUMBAI'
      AND DATE(expirytime) BETWEEN %(start_date)s AND %(end_date)s
    GROUP BY 1
    ORDER BY cnt DESC
    LIMIT 20
    """
    sample_df = run_query(sample_query, {"start_date": start_date, "end_date": end_date}, query_tag="debug-num-trips")
    sample_df.columns = [c.lower() for c in sample_df.columns]

    return {
        "raw_counts": raw_df.to_dict(orient="records")[0] if not raw_df.empty else {},
        "by_pass_type": type_df.to_dict(orient="records"),
        "num_of_trips_distribution": sample_df.to_dict(orient="records"),
    }
