import os
import re
import shutil
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.core.security import get_current_employee, require_roles
from app.database.connection import get_db
from app.models.document import Document
from app.models.employee import Employee
from app.schemas.document import DocumentResponse, DocumentUploadResponse
from app.services.document_service import (
    ALLOWED_DOC_ROLES,
    get_accessible_documents,
    get_accessible_document_by_id,
    normalize_allowed_role,
    normalize_country,
)
from app.services.ingestion_service import ingest_document
from app.services.vector_store_service import delete_document_vectors

router = APIRouter(prefix="/documents", tags=["Documents"])

MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", str(20 * 1024 * 1024)))


def _upload_dir() -> str:
    return os.getenv("DOCUMENTS_DIR", os.path.join("data", "documents"))


def _sanitize_filename(filename: str) -> str:
    base = os.path.basename(filename or "")
    base = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    return base[:150] or "document.pdf"


@router.get("/", response_model=list[DocumentResponse])
def list_documents(
    current_employee: Employee = Depends(get_current_employee),
    db: Session = Depends(get_db),
):
    """List only documents authorized for current employee."""
    return get_accessible_documents(db, current_employee)


@router.get("/{document_id}", response_model=DocumentResponse)
def get_document_metadata(
    document_id: int,
    current_employee: Employee = Depends(get_current_employee),
    db: Session = Depends(get_db),
):
    document = get_accessible_document_by_id(db, current_employee, document_id)
    if not document:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    return document


@router.get("/{document_id}/download")
def download_document(
    document_id: int,
    current_employee: Employee = Depends(get_current_employee),
    db: Session = Depends(get_db),
):
    """Authorized PDF download ONLY (direct file path is never exposed)."""
    document = get_accessible_document_by_id(db, current_employee, document_id)
    if not document:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    file_path = os.path.join(_upload_dir(), os.path.basename(document.file_name))
    if not os.path.isfile(file_path):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document file unavailable")

    with open(file_path, "rb") as f:
        content = f.read()
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{os.path.basename(document.file_name)}"'},
    )


@router.post("/upload", response_model=DocumentUploadResponse, status_code=status.HTTP_201_CREATED)
def upload_document(
    title: Annotated[str, Form(...)],
    category: Annotated[str, Form(...)],
    country: Annotated[str, Form(...)],
    allowed_role: Annotated[str, Form(...)],
    file: Annotated[UploadFile, File(...)],
    current_employee: Employee = Depends(require_roles("HR")),
    db: Session = Depends(get_db),
):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed")
    if file.content_type not in ("application/pdf", "application/octet-stream"):
        raise HTTPException(status_code=400, detail="Invalid PDF content type")

    country_n = normalize_country(country)
    role_n = normalize_allowed_role(allowed_role)
    title_n = (title or "").strip()
    category_n = (category or "").strip()
    if not country_n or not title_n or not category_n or not role_n:
        raise HTTPException(status_code=400, detail="Missing required document metadata")
    if role_n not in ALLOWED_DOC_ROLES:
        raise HTTPException(status_code=400, detail="Invalid allowed role")

    file.file.seek(0, os.SEEK_END)
    size = file.file.tell()
    file.file.seek(0)
    if size == 0:
        raise HTTPException(status_code=400, detail="Empty PDF file")
    if size > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="PDF exceeds maximum allowed size")

    upload_dir = _upload_dir()
    os.makedirs(upload_dir, exist_ok=True)
    unique_filename = f"{uuid.uuid4().hex}_{_sanitize_filename(file.filename)}"
    file_path = os.path.join(upload_dir, unique_filename)

    document = None
    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        # Verify PDF signature before persisting metadata.
        with open(file_path, "rb") as check:
            if check.read(5) != b"%PDF-":
                raise HTTPException(status_code=400, detail="Invalid PDF file content")

        document = Document(
            title=title_n,
            file_name=unique_filename,
            category=category_n,
            country=country_n,
            allowed_role=role_n,
            is_active=True,
        )
        db.add(document)
        db.commit()
        db.refresh(document)

        result = ingest_document(
            file_path=file_path,
            document_id=document.id,
            title=document.title,
            file_name=document.file_name,
            country=document.country,
            allowed_role=document.allowed_role,
        )
        return {
            "message": "Document uploaded and indexed successfully",
            "document_id": document.id,
            "ingestion": result,
        }
    except HTTPException:
        db.rollback()
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except OSError:
                pass
        raise
    except Exception:
        db.rollback()
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except OSError:
                pass
        raise HTTPException(status_code=500, detail="Document upload/ingestion failed")
    finally:
        file.file.close()


@router.patch("/{document_id}/deactivate")
def deactivate_document(
    document_id: int,
    current_employee: Employee = Depends(require_roles("HR")),
    db: Session = Depends(get_db),
):
    """Soft-delete: hide from access and retrieval without destroying audit trail."""
    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    document.is_active = False
    db.commit()
    delete_document_vectors(document_id)
    return {"message": "Document deactivated", "document_id": document_id}
