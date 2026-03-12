"""
database/crud.py
Generic, table-agnostic CRUD helpers.
No references to specific table names or column names.

Changes from SQLite version:
- conn.execute() -> explicit cursor.execute() (pyodbc requires this)
- dict(row) -> dict(zip(columns, row)) (pyodbc rows are tuples, not dicts)
- with get_connection() as conn -> explicit conn + conn.close()
- rowid fallback removed -> use SCOPE_IDENTITY() for auto-increment PKs
"""

from datetime import datetime

from database.connection import get_connection


def _rows_to_dicts(cursor, rows) -> list[dict]:
    """Convert pyodbc row tuples to dicts using cursor.description for column names."""
    columns = [col[0] for col in cursor.description]
    return [dict(zip(columns, row)) for row in rows]


def _row_to_dict(cursor, row) -> dict | None:
    """Convert a single pyodbc row tuple to dict, or None."""
    if row is None:
        return None
    columns = [col[0] for col in cursor.description]
    return dict(zip(columns, row))


def get_records(table: str, filters: dict = None) -> list[dict]:
    """
    SELECT all rows from *table*, optionally filtered by equality on each
    key/value pair in *filters* (None values are skipped).
    Returns a list of dicts.
    """
    query = f"SELECT * FROM {table} WHERE 1=1"
    params = []
    if filters:
        for column, value in filters.items():
            if value is not None:
                query += f" AND {column} = ?"
                params.append(value)
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(query, params)
        rows = cursor.fetchall()
        return _rows_to_dicts(cursor, rows)
    finally:
        conn.close()


def get_record_by_id(
    table: str,
    record_id,
    id_column: str = "id",
) -> dict | None:
    """Return a single row as a dict, or None if not found."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            f"SELECT * FROM {table} WHERE {id_column} = ?",
            (record_id,),
        )
        row = cursor.fetchone()
        return _row_to_dict(cursor, row)
    finally:
        conn.close()


def update_record(
    table: str,
    record_id,
    updates: dict,
    allowed_fields: set,
    id_column: str = "id",
) -> dict | None:
    """
    Update *allowed_fields* on the row identified by *record_id*.
    Returns the updated row dict, or None if the row does not exist.
    """
    filtered = {k: v for k, v in updates.items() if k in allowed_fields}
    existing = get_record_by_id(table, record_id, id_column)
    if existing is None:
        return None
    if not filtered:
        return existing

    filtered["updated_at"] = datetime.utcnow().isoformat()
    set_clause = ", ".join(f"{k} = ?" for k in filtered)
    values = list(filtered.values()) + [record_id]

    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            f"UPDATE {table} SET {set_clause} WHERE {id_column} = ?",
            values,
        )
        conn.commit()
    finally:
        conn.close()

    return get_record_by_id(table, record_id, id_column)


def insert_record(table: str, data: dict, id_column: str = "id") -> dict:
    """
    Insert a row built from *data* and return the inserted row.
    For text PKs supply the PK value in *data* and set *id_column* to match.
    For auto-increment PKs, uses SCOPE_IDENTITY() to fetch the new row.
    """
    columns = ", ".join(data.keys())
    placeholders = ", ".join("?" for _ in data)
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            f"INSERT INTO {table} ({columns}) VALUES ({placeholders})",
            list(data.values()),
        )
        conn.commit()

        if id_column in data:
            cursor.execute(
                f"SELECT * FROM {table} WHERE {id_column} = ?",
                (data[id_column],),
            )
        else:
            # SCOPE_IDENTITY() returns the last auto-increment id in this session
            cursor.execute("SELECT SCOPE_IDENTITY()")
            new_id = cursor.fetchone()[0]
            cursor.execute(
                f"SELECT * FROM {table} WHERE {id_column} = ?", (new_id,),
            )

        row = cursor.fetchone()
        return _row_to_dict(cursor, row) or dict(data)
    finally:
        conn.close()