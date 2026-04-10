"""
Scorecard category classification for forecast trips.
Categories: long_peak, short_peak, short_offpeak, short_weekends
"""


def classify_trip(length_category: str, is_peak: bool, day_type: str) -> str:
    """
    Classify a trip into a scorecard bucket.

    Args:
        length_category: "Long" or "Short"
        is_peak: True if peak trip
        day_type: "weekday", "saturday_135", "saturday_24", or "sunday"
    """
    is_weekend = day_type in ("saturday_135", "saturday_24", "sunday")
    is_long = (length_category or "").strip().lower() == "long"

    if is_weekend:
        if is_long:
            return "long_peak"  # Long weekend trips tracked with long_peak
        return "short_weekends"

    if is_long:
        return "long_peak"

    # Short weekday
    return "short_peak" if is_peak else "short_offpeak"


CATEGORY_LABELS = {
    "long_peak": "Long Peak",
    "short_peak": "Short Peak",
    "short_offpeak": "Short Off Peak",
    "short_weekends": "Short Weekends",
}

ALL_CATEGORIES = list(CATEGORY_LABELS.keys())
