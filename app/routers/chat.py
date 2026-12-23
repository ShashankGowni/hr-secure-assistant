
import os
import shutil

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.core.security import get_current_employee, require_roles
from app.models.employee import Employee
from app.models.document import Document
from app.services.document_service import get_accessible_documents
from app.services.ingestion_service import ingest_document

router = APIRouter(prefix="/documents", tags=["Documents"])


@router.get("/")
def list_documents(
    current_employee: Employee = Depends(get_current_employee),
    db: Session = Depends(get_db)
):
    return get_accessible_documents(db, current_employee)


@router.post("/upload")
def upload_document(
    title: str = Form(...),
    category: str = Form(...),
    country: str = Form(...),
    allowed_role: str = Form(...),
    file: UploadFile = File(...),
    current_employee: Employee = Depends(require_roles("HR")),
    db: Session = Depends(get_db)
):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed")

    if file.content_type != "application/pdf":
        raise HTTPException(status_code=400, detail="Invalid PDF content type")

    if allowed_role not in ["HR", "Employee", "Manager", "All"]:
        raise HTTPException(status_code=400, detail="Invalid allowed role")

    upload_dir = "data/documents"
    os.makedirs(upload_dir, exist_ok=True)

    safe_filename = os.path.basename(file.filename)
    file_path = os.path.join(upload_dir, safe_filename)

    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        document = Document(
            title=title,
            file_name=safe_filename,
            category=category,
            country=country,
            allowed_role=allowed_role,
            is_active=True
        )

        db.add(document)
        db.commit()
        db.refresh(document)

        result = ingest_document(
            file_path=file_path,
            document_id=document.id
        )

        return {
            "message": "Document uploaded and indexed successfully",
            "document_id": document.id,
            "ingestion": result
        }

    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Document ingestion failed: {str(error)}"
        )

    finally:
        file.file.close()
