import shutil
import sqlite3
from pathlib import Path

from app import db

LEGACY = Path(__file__).resolve().parent.parent / "sample_data" / "legacy_documents.db"


def _rows(path):
    conn = sqlite3.connect(path)
    rows = conn.execute("SELECT id, applicant_name, file_path, total_amount, created_at FROM documents ORDER BY id").fetchall()
    conn.close()
    return rows


def test_legacy_database_is_upgraded_without_losing_records(tmp_path):
    copy = tmp_path / "documents.db"
    shutil.copy(LEGACY, copy)
    before = _rows(copy)
    db.init_db(copy)
    db.init_db(copy)  # running twice must be harmless
    assert _rows(copy) == before  # nothing lost or changed
    for r in db.list_documents(db_path=copy):
        assert r["application_date"] == r["created_at"][:10]
        assert r["currency"] == "BDT"


def test_monthly_report_groups_by_month(tmp_path):
    copy = tmp_path / "documents.db"
    shutil.copy(LEGACY, copy)
    db.init_db(copy)
    db.save_document("New", "x.docx", 100.25, db_path=copy, application_date="2026-11-30")
    db.save_document("Other year", "y.docx", 999, db_path=copy, application_date="2025-11-30")
    report = db.monthly_report(2026, db_path=copy)
    assert len(report) == 12
    by_month = {r["month"]: r for r in report}
    assert by_month["2026-01"]["document_count"] == 0
    assert by_month["2026-10"]["document_count"] == 2
    assert by_month["2026-10"]["total_amount"] == 5800.5
    assert by_month["2026-11"]["document_count"] == 4
    assert by_month["2026-12"]["document_count"] == 1


def test_monthly_report_separates_currencies(tmp_path):
    f = tmp_path / "documents.db"
    db.init_db(f)
    db.save_document("A", "a.docx", 3200, db_path=f, application_date="2026-12-01")
    db.save_document("B", "b.docx", 40.75, db_path=f, application_date="2026-12-02", currency="USD")
    dec = db.monthly_report(2026, db_path=f)[11]
    assert dec["document_count"] == 2
    assert dec["totals_by_currency"] == {"BDT": 3200.0, "USD": 40.75}