import json
import queue
import re
from contextlib import contextmanager

import snowflake.connector
import pandas as pd
from config import SNOWFLAKE_CONFIG

BLOCKED_KEYWORDS = {"INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "CREATE", "TRUNCATE", "MERGE", "REPLACE", "GRANT", "REVOKE"}

# Thread-local storage for the current authenticated user
_current_user = {"email": None}


def set_query_user(email: str):
    """Called by routers/middleware to tag who is running the query."""
    _current_user["email"] = email


class SnowflakePool:
    def __init__(self, config, pool_size=3):
        self._config = {**config, "client_session_keep_alive": True}
        self._pool = queue.Queue(maxsize=pool_size)
        for _ in range(pool_size):
            self._pool.put(self._create_conn())

    def _create_conn(self):
        return snowflake.connector.connect(**self._config)

    @contextmanager
    def connection(self):
        conn = self._pool.get(timeout=60)
        try:
            yield conn
        except Exception:
            try:
                conn.close()
            except Exception:
                pass
            self._pool.put(self._create_conn())
            raise
        else:
            self._pool.put(conn)


_pool = SnowflakePool(SNOWFLAKE_CONFIG, pool_size=3)


def get_connection():
    return _pool.connection()


def _validate_readonly(sql: str):
    """Reject any non-SELECT statement."""
    stripped = sql.strip().upper()
    first_word = stripped.split()[0] if stripped else ""
    if first_word in BLOCKED_KEYWORDS:
        raise PermissionError(f"Only SELECT queries are allowed. Blocked: {first_word}")
    if first_word == "WITH":
        for keyword in BLOCKED_KEYWORDS:
            if re.search(rf'(?<![_A-Z]){keyword}(?![_A-Z])', stripped):
                if re.search(rf'(?<![_A-Z]){keyword}\s+(INTO|FROM|TABLE|SET|INDEX)\b', stripped):
                    raise PermissionError(f"Only SELECT queries are allowed. Blocked: {keyword} inside CTE")


def run_query(sql: str, params: dict = None, query_tag: str = None) -> pd.DataFrame:
    _validate_readonly(sql)
    with get_connection() as conn:
        cursor = conn.cursor()
        tag = json.dumps({
            "app": "customer-impact-scorecard",
            "endpoint": query_tag or "unknown",
            "user": _current_user.get("email") or "anonymous",
        })
        cursor.execute(f"ALTER SESSION SET QUERY_TAG = '{tag}'")
        if params:
            cursor.execute(sql, params)
        else:
            cursor.execute(sql)
        columns = [desc[0] for desc in cursor.description]
        rows = cursor.fetchall()
        return pd.DataFrame(rows, columns=columns)
