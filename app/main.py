from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, Query

from app import db
from app.models import ApplicationRequest
from app.services import build_context, render_document


@asynccontextmanager
async def lifespan(_app):
    db.init_db()  # runs at start-up: creates the DB or upgrades an old schema
    yield


app = FastAPI(title="Application Document Generator", lifespan=lifespan)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/generate")
def generate(request: ApplicationRequest):
    data = request.model_dump()
    context = build_context(data)
    file_path = render_document(context)
    doc_id = db.save_document(
        context["applicant_name"],
        str(file_path),
        context["total"],
        application_date=data["application_date"],
        currency=context["currency"],
    )
    return {
        "id": doc_id,
        "file_path": str(file_path),
        "total": context["total_display"],
        "currency": context["currency"],
    }


@app.get("/documents")
def documents(name: Optional[str] = None):
    if name:
        return db.search_documents(name)
    return db.list_documents()


@app.get("/reports/monthly")
def monthly_report(year: int = Query(..., ge=1900, le=9999, description="e.g. 2026")):
    """Number of documents and total amount per month of the given year."""
    return db.monthly_report(year)