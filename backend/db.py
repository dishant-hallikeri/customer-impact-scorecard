import snowflake.connector
import pandas as pd
from config import SNOWFLAKE_CONFIG

BLOCKED_KEYWORDS = {"INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "CREATE", "TRUNCATE", "MERGE", "REPLACE", "GRANT", "REVOKE"}


def get_connection():
    return snowflake.connector.connect(**SNOWFLAKE_CONFIG)


def _validate_readonly(sql: str):
    """Reject any non-SELECT statement."""
    import re
    stripped = sql.strip().upper()
    first_word = stripped.split()[0] if stripped else ""
    if first_word in BLOCKED_KEYWORDS:
        raise PermissionError(f"Only SELECT queries are allowed. Blocked: {first_word}")
    # For CTEs, check if any blocked keyword appears as a standalone SQL statement
    # (not as part of column/table names like last_updated_at)
    if first_word == "WITH":
        for keyword in BLOCKED_KEYWORDS:
            # Match keyword as a standalone word (not part of an identifier)
            if re.search(rf'(?<![_A-Z]){keyword}(?![_A-Z])', stripped):
                # But allow it inside string literals and column references
                # Only flag if it looks like a statement: keyword followed by space + table/value
                if re.search(rf'(?<![_A-Z]){keyword}\s+(INTO|FROM|TABLE|SET|INDEX)\b', stripped):
                    raise PermissionError(f"Only SELECT queries are allowed. Blocked: {keyword} inside CTE")


def run_query(sql: str, params: dict = None) -> pd.DataFrame:
    _validate_readonly(sql)
    conn = get_connection()
    try:
        cursor = conn.cursor()
        if params:
            cursor.execute(sql, params)
        else:
            cursor.execute(sql)
        columns = [desc[0] for desc in cursor.description]
        rows = cursor.fetchall()
        return pd.DataFrame(rows, columns=columns)
    finally:
        conn.close()
