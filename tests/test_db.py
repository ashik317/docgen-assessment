from app import db


def test_saved_record_has_correct_fields(tmp_path):
    db_file = tmp_path / "test.db"
    db.init_db(db_file)
    doc_id = db.save_document("Rahim Uddin", "output/Rahim_Uddin.docx", 400.0, db_path=db_file)

    record = db.get_document(doc_id, db_path=db_file)
    assert record["applicant_name"] == "Rahim Uddin"
    assert record["file_path"] == "output/Rahim_Uddin.docx"
    assert record["total_amount"] == 400.0


def test_list_documents_newest_first(tmp_path):
    db_file = tmp_path / "test.db"
    db.init_db(db_file)
    db.save_document("First", "a.docx", 1, db_path=db_file)
    db.save_document("Second", "b.docx", 2, db_path=db_file)

    records = db.list_documents(db_path=db_file)
    assert [r["applicant_name"] for r in records] == ["Second", "First"]




def test_search_with_apostrophe_does_not_crash(tmp_path):
    # Added: "Sean O'Brien" broke the f-string SQL (sqlite3.OperationalError HTTP 500).
    db_file = tmp_path / "test.db"
    db.init_db(db_file)
    db.save_document("Sean O'Brien", "a.docx", 1, db_path=db_file)
    db.save_document("Rahim Uddin", "b.docx", 2, db_path=db_file)
    assert [r["applicant_name"] for r in db.search_documents("O'Brien", db_path=db_file)] == ["Sean O'Brien"]


def test_search_is_not_sql_injectable(tmp_path):
    # Added: this input used to return every record in the table.
    db_file = tmp_path / "test.db"
    db.init_db(db_file)
    db.save_document("Rahim Uddin", "a.docx", 1, db_path=db_file)
    assert db.search_documents("x' OR '1'='1", db_path=db_file) == []
    assert db.search_documents("%", db_path=db_file) == []