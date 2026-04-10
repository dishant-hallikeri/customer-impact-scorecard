"""
Route name ↔ route_id mapper using route_categories.csv.
Loaded once at module level; provides fuzzy fallback.
"""

import csv
import difflib
import os
import logging

logger = logging.getLogger("route-mapper")

CSV_PATH = os.path.join(os.path.dirname(__file__), "..", "route_categories.csv")

# Manual aliases: trip table short-name -> route_id in route_categories.csv
_ALIASES: dict[str, str] = {
    "kharghar-colaba": "ChjScBPC",          # Nerul-Colaba (Kharghar end)
    "colaba-kharghar": "BGqPnasi",          # BKC-kharghar
    "churchgate-wtc": "ZLEJLERl",           # Churchgate-World Trade Center
    "wtc-churchgate": "iOvxWgBk",           # World Trade Center-Churchgate
    "bkc-thane": "nSxOUcTW",               # BKC - Thane (Best)
    "colaba-nerul via mthl": "rjWmFiMt",    # Colaba-Nerul
    "nerul-colaba via mthl": "ChjScBPC",    # Nerul-Colaba
    "colaba-anik-airport": "YiJrcSwB",      # BKC - Airport (closest)
    "colaba-anik-colaba": "gdCJBXdu",       # Colaba - Sion
    "kharghar-airport": "DfffQZZK",         # Kharghar to CSMIA
    "chembur-navi mumbai airport": "GwtRZIkN",  # Navi Mumbai Airport - Thane
    "juhu-ghansoli": "BKOMzhsd",            # BKC - Ghansoli
    "goregaon-mithagar via gb road": "ezdNboey",      # Goregaon - Thane
    "goregaon-mithagar via gb road (exp)": "oDwXNUry", # Goregaon-Thane Express
    "mithagar to goregaon via gb road": "ezdNboey",
    "mithagar to goregaon via gb road (exp)": "oDwXNUry",
    "bandra-anik charging-taloja": "UNApsbnL",  # Andheri - Kharghar
    "bpcl refinery mahul chembur-panvel": "SIgewBbU",   # BKC - Chembur
    "panvel-bpcl refinery mahul chembur": "SIgewBbU",
    "bkc-thane hiranandani via kolshet": "rJtdYbVq",        # BKC - Thane(Via Hiranandani)
    "bkc-thane hiranandani via kolshet (exp)": "rJtdYbVq",
    "thane hiranandani via kolshet-bkc": "uwUdjJSN",        # Thane - BKC(Via Hiranandani)
    "thane hiranandani via kolshet-bkc (exp)": "uwUdjJSN",
    "thane vasant vihar-bkc": "mEKjkmZW",    # Thane-BKC (via Vasant Vihar)
}

# Lookup dicts built at import time
_by_name: dict[str, dict] = {}
_by_id: dict[str, dict] = {}
_all_names: list[str] = []
_unmapped: set[str] = set()


def _normalize(name: str) -> str:
    return name.strip().lower().replace(" - ", "-").replace("  ", " ")


def _load():
    global _by_name, _by_id, _all_names
    if _by_id:
        return
    with open(CSV_PATH, "r") as f:
        reader = csv.DictReader(f)
        for row in reader:
            route_id = row.get("ROUTE_ID", "").strip()
            route_name = row.get("ROUTE_NAME", "").strip()
            length_cat = row.get("LENGTH_CATEGORY", "").strip()
            route_length = row.get("ROUTE_LENGTH_KM", "0")

            if not route_id:
                continue

            try:
                route_length_km = float(route_length)
            except (ValueError, TypeError):
                route_length_km = 0.0

            info = {
                "route_id": route_id,
                "route_name": route_name,
                "length_category": length_cat or ("Long" if route_length_km >= 15 else "Short"),
                "route_length_km": route_length_km,
            }
            _by_id[route_id] = info
            if route_name:
                _by_name[_normalize(route_name)] = info
                _all_names.append(_normalize(route_name))

    logger.info("Loaded %d routes from route_categories.csv", len(_by_id))


_load()


def map_route_name(name: str) -> dict | None:
    """Map a route name to its info dict. Uses fuzzy matching as fallback."""
    if not name:
        return None
    norm = _normalize(name)

    # Exact match
    if norm in _by_name:
        return _by_name[norm]

    # Try alias lookup
    if norm in _ALIASES:
        alias_id = _ALIASES[norm]
        if alias_id in _by_id:
            return _by_id[alias_id]

    # Try matching by route_id directly (some trips store route_id as name)
    if name.strip() in _by_id:
        return _by_id[name.strip()]

    # Fuzzy match
    matches = difflib.get_close_matches(norm, _all_names, n=1, cutoff=0.75)
    if matches:
        return _by_name[matches[0]]

    _unmapped.add(name)
    return None


def get_route_info(route_id: str) -> dict | None:
    """Look up route info by route_id."""
    return _by_id.get(route_id)


def get_unmapped_routes() -> list[str]:
    return sorted(_unmapped)


def clear_unmapped():
    _unmapped.clear()
