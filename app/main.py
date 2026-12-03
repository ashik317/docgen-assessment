from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse

from app import db, services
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




DOCX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

@app.get("/documents/{doc_id}/download")
def download_document(doc_id: int):
    """Return the generated .docx, or 404 if the record or the file does not exist."""
    record = db.get_document(doc_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Document {doc_id} not found")

    output_dir = services.OUTPUT_DIR.resolve()
    path = Path(record["file_path"])
    if not path.is_absolute():  # legacy rows store 'output/Name.docx'
        path = services.BASE_DIR / path
    path = path.resolve()
    # SECURITY: only ever serve files from the output folder, whatever is stored in the DB
    if not path.is_relative_to(output_dir) or not path.is_file():
        raise HTTPException(status_code=404, detail=f"File for document {doc_id} is missing")

    return FileResponse(path, media_type=DOCX_MEDIA_TYPE, filename=path.name)