"""Very small SQLite layer that keeps a record of every generated document."""

import json
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "documents.db"

# Columns added after the first release; init_db() adds any that an old database is missing.
NEW_COLUMNS = {
    "application_date": "TEXT",  # YYYY-MM-DD from the request
    "currency": "TEXT",          # e.g. BDT, USD
}


def get_connection(db_path=None):
    conn = sqlite3.connect(db_path or DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path=None):
    """Create the table, or upgrade an old database. Only ADDs columns, never deletes data."""
    with closing(get_connection(db_path)) as conn:
        conn.isolation_level = None  # manage the transaction ourselves
        conn.execute("BEGIN")
        try:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    applicant_name TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    total_amount REAL NOT NULL,
                    created_at TEXT NOT NULL,
                    application_date TEXT,
                    currency TEXT
                )
                """
            )
            existing = {row["name"] for row in conn.execute("PRAGMA table_info(documents)")}
            for column, sql_type in NEW_COLUMNS.items():
                if column not in existing:  # MIGRATION: old database lacks this column
                    conn.execute(f"ALTER TABLE documents ADD COLUMN {column} {sql_type}")
            # Old records: use the date part of created_at as their application date.
            conn.execute(
                "UPDATE documents SET application_date = substr(created_at, 1, 10) "
                "WHERE application_date IS NULL"
            )
            conn.execute("UPDATE documents SET currency = 'BDT' WHERE currency IS NULL")
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_documents_application_date "
                "ON documents (application_date)"
            )
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")  # on any error the old database stays untouched
            raise


def save_document(applicant_name, file_path, total_amount, db_path=None,
                  application_date=None, currency="BDT"):
    """Insert a record and return its new id."""
    created_at = datetime.now().isoformat(timespec="seconds")
    with closing(get_connection(db_path)) as conn, conn:
        cur = conn.execute(
            "INSERT INTO documents "
            "(applicant_name, file_path, total_amount, created_at, application_date, currency) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (applicant_name, file_path, total_amount, created_at,
             application_date or created_at[:10], currency),
        )
        return cur.lastrowid


def list_documents(db_path=None):
    """Return all document records, newest first."""
    with closing(get_connection(db_path)) as conn:
        rows = conn.execute("SELECT * FROM documents ORDER BY id DESC").fetchall()
    return [dict(r) for r in rows]


def search_documents(name, db_path=None):
    """Return records whose applicant name contains `name` (case-insensitive)."""
    escaped = name.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")  # treat % and _ as normal text
    with closing(get_connection(db_path)) as conn:
        rows = conn.execute(  # FIX: bound parameter instead of f-string (SQL injection)
            "SELECT * FROM documents WHERE applicant_name LIKE ? ESCAPE '\\' ORDER BY id DESC",
            (f"%{escaped}%",),
        ).fetchall()
    return [dict(r) for r in rows]


def get_document(doc_id, db_path=None):
    with closing(get_connection(db_path)) as conn:
        row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
    return dict(row) if row else None


MONTHLY_REPORT_SQL = """
WITH RECURSIVE months(m) AS (
    SELECT 1 UNION ALL SELECT m + 1 FROM months WHERE m < 12
),
per_currency AS (
    SELECT substr(application_date, 1, 7) AS month,
           COALESCE(currency, 'BDT')      AS currency,
           COUNT(*)                       AS n,
           SUM(total_amount)              AS amount
    FROM documents
    WHERE application_date >= :start AND application_date < :end
    GROUP BY 1, 2
),
totals AS (
    SELECT month,
           SUM(n)                                         AS document_count,
           SUM(amount)                                    AS total_amount,
           json_group_object(currency, ROUND(amount, 2)) AS totals_by_currency
    FROM per_currency
    GROUP BY month
)
SELECT printf('%04d-%02d', :year, months.m)       AS month,
       COALESCE(totals.document_count, 0)         AS document_count,
       ROUND(COALESCE(totals.total_amount, 0), 2) AS total_amount,
       COALESCE(totals.totals_by_currency, '{}')  AS totals_by_currency
FROM months
LEFT JOIN totals ON totals.month = printf('%04d-%02d', :year, months.m)
ORDER BY months.m
"""


def monthly_report(year, db_path=None):
    """Documents and total per month of `year` (all 12 months), grouped and summed in SQL."""
    params = {"year": year, "start": f"{year:04d}-01-01", "end": f"{year + 1:04d}-01-01"}
    with closing(get_connection(db_path)) as conn:
        rows = conn.execute(MONTHLY_REPORT_SQL, params).fetchall()
    report = []
    for r in rows:
        row = dict(r)
        row["totals_by_currency"] = json.loads(row["totals_by_currency"])  # only decodes SQL's JSON
        report.append(row)
    return report