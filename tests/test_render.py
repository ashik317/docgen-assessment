import copy

import pytest
from docx import Document

from app import services
from app.services import build_context, render_document

BASIC = {
    "applicant_name": "Rahim Uddin",
    "address": "Dhaka",
    "application_date": "2026-12-03",
    "is_priority": False,
    "remarks": None,
    "items": [
        {"description": "Application fee", "amount": 1500},
        {"description": "Document verification", "amount": 2500.5},
    ],
}


@pytest.fixture(autouse=True)
def tmp_output(tmp_path, monkeypatch):
    monkeypatch.setattr(services, "OUTPUT_DIR", tmp_path)


def _render(data):
    path = render_document(build_context(copy.deepcopy(data)))
    doc = Document(str(path))
    text = "\n".join(p.text for p in doc.paragraphs)
    table = [[c.text for c in row.cells] for row in doc.tables[0].rows]
    return text, table


def test_amount_column_is_filled():
    _, table = _render(BASIC)
    amounts = [row[1] for row in table if row[0] in ("Application fee", "Document verification")]
    assert len(amounts) == 2
    assert all(a.strip() for a in amounts), f"empty Amount cells: {table}"
    assert "2,500.50" in amounts[1]



def test_special_characters_are_kept():
    # Added: & and < used to be treated as XML markup and disappear from the document.
    data = copy.deepcopy(BASIC)
    data["applicant_name"] = "A & B <Ltd>"
    data["remarks"] = "R&D checked, value < 5"
    data["items"][0]["description"] = "Fee \"express\" & 'courier'"
    text, table = _render(data)
    assert "Applicant Name: A & B <Ltd>" in text
    assert "Remarks: R&D checked, value < 5" in text
    assert table[1][0] == "Fee \"express\" & 'courier'"




def test_reference_number_shown_under_name():
    data = copy.deepcopy(BASIC)
    data["reference_number"] = "YASS-2026-0142"
    text, _ = _render(data)
    lines = text.split("\n")
    i = lines.index("Applicant Name: Rahim Uddin")
    assert lines[i + 1] == "Reference No: YASS-2026-0142"


@pytest.mark.parametrize("ref", [None, "", "   "])
def test_reference_number_line_absent_when_missing(ref):
    data = copy.deepcopy(BASIC)
    data["reference_number"] = ref
    text, _ = _render(data)
    lines = text.split("\n")
    assert "Reference" not in text and "None" not in text
    i = lines.index("Applicant Name: Rahim Uddin")
    assert lines[i + 1].startswith("Address:")  # no empty line left behind