"""
SQLite connection manager for the audit trail.

Designed for easy swap to MySQL/PostgreSQL later:
- All DB-specific logic lives in this file
- Callers use get_connection() and never import sqlite3 directly
"""

import pathlib
import sqlite3
import threading

DB_PATH = pathlib.Path(__file__).resolve().parent.parent / "data" / "audit_trail.db"
SCHEMA_PATH = pathlib.Path(__file__).resolve().parent / "schema.sql"

_local = threading.local()


def get_connection() -> sqlite3.Connection:
    """Get a thread-local SQLite connection. Creates DB + schema on first call."""
    if not hasattr(_local, "conn") or _local.conn is None:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(DB_PATH), timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")

        # Initialize schema if needed
        schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
        conn.executescript(schema_sql)

        _local.conn = conn
    return _local.conn


def close():
    """Close the thread-local connection."""
    if hasattr(_local, "conn") and _local.conn is not None:
        _local.conn.close()
        _local.conn = None
