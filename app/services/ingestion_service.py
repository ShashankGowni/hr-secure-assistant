
from app.services.document_service import extract_text_from_pdf
from app.services.chunking_service import chunk_text
from app.services.embedding_service import generate_embeddings
from app.services.vector_store_service import store_embeddings


def ingest_document(file_path: str, document_id: int):

    # Step 1: Extract text from PDF
    extracted_text = extract_text_from_pdf(file_path)

    if not extracted_text.strip():
        raise ValueError("No text could be extracted from PDF")

    # Step 2: Split text into chunks
    chunks = chunk_text(
        extracted_text,
        chunk_size=1000,
        chunk_overlap=150
    )

    # Step 3: Prepare chunk metadata
    processed_chunks = []

    for index, chunk in enumerate(chunks):
        processed_chunks.append({
            "document_id": document_id,
            "chunk_index": index,
            "content": chunk
        })

    # Step 4: Generate embeddings
    embedded_chunks = generate_embeddings(processed_chunks)

    # Step 5: Store chunks and embeddings
    stored_count = store_embeddings(embedded_chunks)

    return {
        "document_id": document_id,
        "total_chunks": len(chunks),
        "stored_chunks": stored_count,
        "status": "success"
    }
