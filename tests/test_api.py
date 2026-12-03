import copy
import json
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import db, services
from app.main import app

SAMPLES = Path(__file__).resolve().parent.parent / "sample_data"


def sample(name):
    return json.loads((SAMPLES / name).read_text(encoding="utf-8"))


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "documents.db")
    monkeypatch.setattr(services, "OUTPUT_DIR", tmp_path / "output")
    with TestClient(app) as c:
        db.init_db()
        yield c


def test_generate_basic(client):
    r = client.post("/generate", json=sample("request_basic.json"))
    assert r.status_code == 200, r.text
    assert r.json()["total"] == "4,300.50"


def test_generate_without_address(client):
    assert client.post("/generate", json=sample("request_no_address.json")).status_code == 200


def test_invalid_sample_returns_422_with_clear_messages(client):
    r = client.post("/generate", json=sample("request_invalid.json"))
    assert r.status_code == 422
    body = json.dumps(r.json())
    assert "not a real calendar date" in body
    assert "greater than 0" in body


@pytest.mark.parametrize(
    "change",
    [
        lambda d: d.update(items=[]),
        lambda d: d["items"][0].update(amount=0),
        lambda d: d["items"][0].update(amount=-1),
        lambda d: d.update(application_date="03-12-2026"),
        lambda d: d.update(application_date="2026-2-3"),
        lambda d: d.update(application_date=(date.today() + timedelta(days=1)).isoformat()),
        lambda d: d.update(applicant_name="   "),
    ],
)
def test_invalid_requests_return_422(client, change):
    data = copy.deepcopy(sample("request_basic.json"))
    change(data)
    assert client.post("/generate", json=data).status_code == 422


def test_documents_list_and_search(client):
    client.post("/generate", json=sample("request_obrien.json"))
    docs = client.get("/documents").json()
    assert docs[0]["applicant_name"] == "Sean O'Brien"
    assert len(client.get("/documents", params={"name": "O'Brien"}).json()) == 1


def test_download(client):
    doc_id = client.post("/generate", json=sample("request_basic.json")).json()["id"]
    r = client.get(f"/documents/{doc_id}/download")
    assert r.status_code == 200
    assert r.content[:2] == b"PK"  # .docx is a zip file


def test_download_unknown_id_is_404(client):
    assert client.get("/documents/99999/download").status_code == 404


def test_download_missing_file_is_404(client):
    body = client.post("/generate", json=sample("request_basic.json")).json()
    Path(body["file_path"]).unlink()
    assert client.get(f"/documents/{body['id']}/download").status_code == 404


def test_download_never_serves_files_outside_output(client):
    doc_id = db.save_document("Evil", "C:/Windows/win.ini", 1)
    assert client.get(f"/documents/{doc_id}/download").status_code == 404


def test_monthly_report_endpoint(client):
    client.post("/generate", json=sample("request_new_fields.json"))  # dated 2026-12-02, USD
    r = client.get("/reports/monthly", params={"year": 2026})
    assert r.status_code == 200
    assert r.json()[11]["totals_by_currency"] == {"USD": 40.75}
    assert client.get("/reports/monthly").status_code == 422