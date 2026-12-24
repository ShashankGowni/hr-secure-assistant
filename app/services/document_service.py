from sqlalchemy import func
from sqlalchemy.orm import Session
from app.models.document import Document
from app.models.role import Role
from app.models.employee import Employee

import os
import pymupdf
import pytesseract
from PIL import Image

ALLOWED_DOC_ROLES = {"HR", "Employee", "Manager", "All"}


def normalize_country(country: str) -> str:
    return (country or "").strip().upper()


def normalize_allowed_role(role: str) -> str:
    r = (role or "").strip()
    if not r:
        return r
    upper = r.upper()
    if upper == "HR":
        return "HR"
    if upper == "ALL":
        return "All"
    return r.capitalize()


def _configure_tesseract() -> None:
    """Configure Tesseract path from env when provided (portable default)."""
    cmd = os.getenv("TESSERACT_CMD")
    if cmd:
        pytesseract.pytesseract.tesseract_cmd = cmd


def get_accessible_documents(db: Session, employee: Employee):
    """Return active docs accessible by country/global + role policy."""
    role = db.query(Role).filter(Role.id == employee.role_id).first()
    if not role:
        return []

    role_name = normalize_allowed_role(role.name)
    employee_country = normalize_country(employee.country)

    q = db.query(Document).filter(Document.is_active == True)  # noqa: E712
    # Global policies use country "ALL"; otherwise country must match.
    q = q.filter(func.upper(Document.country).in_([employee_country, "ALL"]))
    # Role policy: employee sees docs for their role or docs marked All.
    q = q.filter(Document.allowed_role.in_([role_name, "All"]))
    return q.order_by(Document.id.desc()).all()


def get_accessible_document_by_id(db: Session, employee: Employee, document_id: int):
    for doc in get_accessible_documents(db, employee):
        if doc.id == document_id:
            return doc
    return None


def extract_text_from_pdf(file_path: str):
    """Extract text per page; OCR fallback for scanned/image pages."""
    _configure_tesseract()
    extracted_text = ""
    pdf_document = pymupdf.open(file_path)
    try:
        for page_number, page in enumerate(pdf_document):
            page_text = page.get_text("text") or ""
            if not page_text.strip():
                pix = page.get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False)
                image = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                try:
                    page_text = pytesseract.image_to_string(image, lang="eng") or ""
                except Exception:
                    # OCR may be unavailable in some environments; keep extraction best-effort.
                    page_text = ""
            extracted_text += f"\n--- Page {page_number + 1} ---\n{page_text}"
    finally:
        pdf_document.close()
    return extracted_text
