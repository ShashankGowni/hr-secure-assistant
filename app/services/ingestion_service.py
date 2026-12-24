from app.services.document_service import extract_text_from_pdf
from app.services.chunking_service import chunk_text
from app.services.embedding_service import generate_embeddings
from app.services.vector_store_service import store_embeddings


def ingest_document(
    file_path: str,
    document_id: int,
    *,
    title: str = "",
    file_name: str = "",
    country: str = "",
    allowed_role: str = "",
):
    extracted_text = extract_text_from_pdf(file_path)
    if not extracted_text.strip():
        raise ValueError("No text could be extracted from PDF")

    chunks = chunk_text(extracted_text, chunk_size=1000, chunk_overlap=150)

    processed_chunks = []
    for index, chunk in enumerate(chunks):
        # Page marker emitted by extract_text_from_pdf ("--- Page N ---").
        page = 0
        marker = "--- Page "
        pos = chunk.rfind(marker)
        if pos != -1:
            tail = chunk[pos + len(marker) :]
            num = "".join(ch for ch in tail[:5] if ch.isdigit())
            page = int(num) if num else 0
        processed_chunks.append(
            {
                "document_id": document_id,
                "chunk_index": index,
                "content": chunk,
                "title": title,
                "file_name": file_name,
                "country": country,
                "allowed_role": allowed_role,
                "page": page,
            }
        )

    embedded_chunks = generate_embeddings(processed_chunks)
    stored_count = store_embeddings(embedded_chunks)
    return {
        "document_id": document_id,
        "total_chunks": len(chunks),
        "stored_chunks": stored_count,
        "status": "success",
    }
