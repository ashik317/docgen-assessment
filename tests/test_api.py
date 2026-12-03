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