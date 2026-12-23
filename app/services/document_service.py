
from sqlalchemy.orm import Session
from app.models.document import Document
from app.models.role import Role
from app.models.employee import Employee

import pymupdf
import pytesseract
from PIL import Image


# Configure Tesseract OCR executable
pytesseract.pytesseract.tesseract_cmd = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)


def get_accessible_documents(
    db: Session,
    employee: Employee
):
    # Find the employee's role
    role = db.query(Role).filter(
        Role.id == employee.role_id
    ).first()

    if not role:
        return []

    # Return only active documents matching country and role
    documents = db.query(Document).filter(
        Document.country == employee.country,
        Document.is_active == True,
        Document.allowed_role.in_([role.name, "All"])
    ).all()

    return documents


def extract_text_from_pdf(file_path: str):
    extracted_text = ""

    # Open PDF
    pdf_document = pymupdf.open(file_path)

    try:
        for page_number, page in enumerate(pdf_document):

            # Step 1: Try extracting normal PDF text
            page_text = page.get_text("text")

            # Step 2: If no text exists, use OCR
            if not page_text.strip():

                # Convert PDF page into an image
                pix = page.get_pixmap(
                    matrix=pymupdf.Matrix(2, 2),
                    alpha=False
                )

                image = Image.frombytes(
                    "RGB",
                    [pix.width, pix.height],
                    pix.samples
                )

                # Extract text using Tesseract OCR
                page_text = pytesseract.image_to_string(
                    image,
                    lang="eng"
                )

            # Store extracted text page by page
            extracted_text += (
                f"\n--- Page {page_number + 1} ---\n"
                + page_text
            )

    finally:
        # Always close the PDF
        pdf_document.close()

    return extracted_text
