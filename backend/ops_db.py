import os
import logging
import psycopg2
import psycopg2.extras
import pandas as pd
from dotenv import load_dotenv
from fastapi import HTTPException

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

logger = logging.getLogger("ops-planning")

OPS_DB_CONFIG = {
    "host": os.getenv("OPS_DB_HOST", "localhost"),
    "port": int(os.getenv("OPS_DB_PORT", "5432")),
    "dbname": os.getenv("OPS_DB_NAME", "ops_planning"),
    "user": os.getenv("OPS_DB_USER", "ops_user"),
    "password": os.getenv("OPS_DB_PASSWORD", "ops_secret"),
}


def get_ops_connection():
    try:
        return psycopg2.connect(**OPS_DB_CONFIG)
    except psycopg2.OperationalError as e:
        logger.error("Database connection failed: %s", e)
        raise HTTPException(status_code=503, detail="Database unavailable")


def init_ops_db():
    """Create tables if they don't exist and run migrations. Called once at app startup."""
    from ops_models import SCHEMA_SQL, MIGRATION_V2_SQL, MIGRATION_V3_SQL, MIGRATION_V4_SQL
    conn = get_ops_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(SCHEMA_SQL)
        conn.commit()
        with conn.cursor() as cur:
            cur.execute(MIGRATION_V2_SQL)
        conn.commit()
        with conn.cursor() as cur:
            cur.execute(MIGRATION_V3_SQL)
        conn.commit()
        with conn.cursor() as cur:
            cur.execute(MIGRATION_V4_SQL)
        conn.commit()
    finally:
        conn.close()


def _sanitize_for_json(records: list) -> list:
    """Replace NaN/NaT with None, convert float IDs to int, clean string 'NaN'."""
    import math
    import numpy as np
    clean = []
    for rec in records:
        row = {}
        for k, v in rec.items():
            if isinstance(v, float) and math.isnan(v):
                row[k] = None
            elif isinstance(v, str) and v.strip().lower() == "nan":
                row[k] = None
            elif isinstance(v, float) and v == int(v) and k.endswith("_id"):
                row[k] = int(v)
            elif hasattr(v, 'item'):  # numpy scalar
                row[k] = v.item()
            else:
                row[k] = v
        clean.append(row)
    return clean


def run_ops_query(sql: str, params: tuple = None) -> pd.DataFrame:
    """Read-only query, returns DataFrame."""
    conn = get_ops_connection()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()
            return pd.DataFrame(rows) if rows else pd.DataFrame()
    except psycopg2.OperationalError as e:
        logger.error("Query failed (connection): %s", e)
        raise HTTPException(status_code=503, detail="Database unavailable")
    except psycopg2.Error as e:
        logger.error("Query failed: %s", e)
        raise HTTPException(status_code=500, detail="Database query error")
    finally:
        conn.close()


def run_ops_write(sql: str, params: tuple = None) -> int:
    """INSERT/UPDATE/DELETE, returns lastrowid or rowcount."""
    conn = get_ops_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            conn.commit()
            try:
                return cur.fetchone()[0]
            except (psycopg2.ProgrammingError, TypeError):
                return cur.rowcount
    except psycopg2.OperationalError as e:
        logger.error("Write failed (connection): %s", e)
        raise HTTPException(status_code=503, detail="Database unavailable")
    except psycopg2.Error as e:
        logger.error("Write failed: %s", e)
        conn.rollback()
        raise
    finally:
        conn.close()


def run_ops_write_many(sql: str, params_list: list) -> int:
    """Bulk INSERT/UPDATE. Returns total rowcount."""
    conn = get_ops_connection()
    try:
        with conn.cursor() as cur:
            psycopg2.extras.execute_batch(cur, sql, params_list)
            conn.commit()
            return cur.rowcount
    except psycopg2.OperationalError as e:
        logger.error("Bulk write failed (connection): %s", e)
        raise HTTPException(status_code=503, detail="Database unavailable")
    except psycopg2.Error as e:
        logger.error("Bulk write failed: %s", e)
        conn.rollback()
        raise
    finally:
        conn.close()


def run_ops_transaction(operations: list) -> list:
    """Run multiple SQL statements in a single transaction."""
    conn = get_ops_connection()
    results = []
    try:
        with conn.cursor() as cur:
            for sql, params in operations:
                cur.execute(sql, params)
                try:
                    results.append(cur.fetchone()[0])
                except (psycopg2.ProgrammingError, TypeError):
                    results.append(cur.rowcount)
            conn.commit()
        return results
    except psycopg2.OperationalError as e:
        logger.error("Transaction failed (connection): %s", e)
        conn.rollback()
        raise HTTPException(status_code=503, detail="Database unavailable")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
