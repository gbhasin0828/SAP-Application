"""
database/utils.py
Audit logging, schema inspection, and ad-hoc query helpers.
Generic — no hardcoded table or column names.

Changes from SQLite version:
- sqlite_master -> INFORMATION_SCHEMA.COLUMNS
- PRAGMA table_info() -> INFORMATION_SCHEMA.COLUMNS query
- sqlite3.OperationalError -> pyodbc.Error
- conn.execute() -> cursor.execute() (pyodbc requires explicit cursor)
- row["name"] dict access -> pyodbc row tuple access via cursor.description
- with get_connection() as conn -> explicit conn + conn.close()
"""

import json
import pyodbc
from datetime import datetime

from database.connection import get_connection
from database.crud import get_record_by_id, update_record


# ── Audit log ──────────────────────────────────────────────────────────────────

def log_audit_entry(
    action: str,
    record_id: str,
    table_name: str,
    changed_fields: list,
    old_values: dict,
    new_values: dict,
    performed_by: str = "SAP Agent",
) -> dict:
    """Write an audit record. Works for any table."""
    now = datetime.utcnow().isoformat()
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO audit_log
              (action, record_id, table_name, changed_fields,
               old_values, new_values, performed_by, performed_at)
            VALUES (?,?,?,?,?,?,?,?)
            """,
            (
                action, record_id, table_name,
                json.dumps(changed_fields),
                json.dumps(old_values),
                json.dumps(new_values),
                performed_by, now,
            ),
        )
        conn.commit()
    finally:
        conn.close()

    return {
        "action": action,
        "record_id": record_id,
        "table_name": table_name,
        "performed_by": performed_by,
        "performed_at": now,
    }


# ── Schema introspection ───────────────────────────────────────────────────────

def get_schema_info() -> dict:
    """
    Return full column metadata for every user table.
    Each column dict contains: column, type, notnull, pk, dflt_value.
    - notnull=1  → field is required
    - pk=1       → primary key, system-managed, exclude from user-facing models
    - dflt_value → server-side default
    """
    schema = {}
    conn = get_connection()
    try:
        cursor = conn.cursor()

        # Get all user tables (excludes system tables)
        cursor.execute("""
            SELECT TABLE_NAME
            FROM INFORMATION_SCHEMA.TABLES
            WHERE TABLE_TYPE = 'BASE TABLE'
            ORDER BY TABLE_NAME
        """)
        tables = [row[0] for row in cursor.fetchall()]

        for table in tables:
            cursor.execute("""
                SELECT
                    c.COLUMN_NAME,
                    c.DATA_TYPE,
                    CASE WHEN c.IS_NULLABLE = 'NO' THEN 1 ELSE 0 END AS notnull,
                    CASE WHEN pk.COLUMN_NAME IS NOT NULL THEN 1 ELSE 0 END AS is_pk,
                    c.COLUMN_DEFAULT
                FROM INFORMATION_SCHEMA.COLUMNS c
                LEFT JOIN (
                    SELECT ku.COLUMN_NAME
                    FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS tc
                    JOIN INFORMATION_SCHEMA.KEY_COLUMN_USAGE ku
                        ON tc.CONSTRAINT_NAME = ku.CONSTRAINT_NAME
                    WHERE tc.CONSTRAINT_TYPE = 'PRIMARY KEY'
                      AND tc.TABLE_NAME = ?
                ) pk ON c.COLUMN_NAME = pk.COLUMN_NAME
                WHERE c.TABLE_NAME = ?
                ORDER BY c.ORDINAL_POSITION
            """, (table, table))

            schema[table] = [
                {
                    "column":     row[0],
                    "type":       row[1],
                    "notnull":    row[2],
                    "pk":         row[3],
                    "dflt_value": row[4],
                }
                for row in cursor.fetchall()
            ]
    finally:
        conn.close()

    return schema


# ── Write helper ───────────────────────────────────────────────────────────────

_SYSTEM_FIELDS = {"id", "created_at", "updated_at", "rowid"}


def execute_write_query(table: str, record_id: str, updates: dict, id_column: str = "id") -> dict:
    """
    Update a record using only fields that already exist on it,
    excluding system-managed columns. Returns updated record or {"error": ...}.
    """
    existing = get_record_by_id(table, record_id, id_column)
    if existing is None:
        return {"error": "Record not found"}
    allowed_fields = set(existing.keys()) - _SYSTEM_FIELDS
    try:
        result = update_record(table, record_id, updates, allowed_fields, id_column)
        return result if result is not None else {"error": "Record not found"}
    except Exception as exc:
        return {"error": str(exc)}


# ── Read helper ────────────────────────────────────────────────────────────────

def execute_natural_query(sql: str, params: list = None) -> list[dict] | dict:
    """Execute a SELECT-only query. Rejects anything else."""
    stripped = sql.strip()
    if not stripped.upper().startswith("SELECT"):
        return {"error": "Only SELECT queries are permitted."}
    if ";" in stripped[:-1]:
        return {"error": "Multi-statement queries are not allowed."}
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(stripped, params or [])
        columns = [col[0] for col in cursor.description]
        rows = cursor.fetchall()
        if not rows:
            return {"error": "Query executed successfully but returned no results."}
        return [dict(zip(columns, row)) for row in rows]
    except pyodbc.Error as exc:
        return {"error": f"SQL error: {exc}"}
    except Exception as exc:
        return {"error": f"Unexpected error: {exc}"}
    finally:
        conn.close()