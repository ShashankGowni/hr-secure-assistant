from pathlib import Path
from pypdf import PdfReader
from app.services.document_service import extract_text_from_pdf

print("========== PDF EXTRACTION TEST ==========")

# Locate the PDF
file_path = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "documents"
    / "india_hr_policies.pdf"
)

# Check whether the PDF exists
print("\n1. PDF File Check")
print("File path:", file_path)
print("PDF exists:", file_path.exists())

if not file_path.exists():
    print("ERROR: PDF file not found!")
else:
    # Read PDF details
    reader = PdfReader(str(file_path))

    print("\n2. PDF Details")
    print("Total pages:", len(reader.pages))

    # Extract text using our service function
    extracted_text = extract_text_from_pdf(str(file_path))

    print("\n3. Extracted PDF Text")
    if extracted_text.strip():
        print(extracted_text[:1000])
    else:
        print("No extractable text found in this PDF.")

    print("\n4. Extraction Summary")
    print("Total characters:", len(extracted_text))
    print("Extraction successful:", bool(extracted_text.strip()))

print("\n========== TEST COMPLETED ==========")