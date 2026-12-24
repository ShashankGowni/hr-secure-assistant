import os
import chromadb

CHROMA_PATH = os.getenv("CHROMA_PATH", "./chroma_db")
COLLECTION_NAME = "hr_documents"

client = chromadb.PersistentClient(path=CHROMA_PATH)
collection = client.get_or_create_collection(
    name=COLLECTION_NAME,
    metadata={"hnsw:space": "cosine"},
)


def store_embeddings(embedded_chunks: list[dict]):
    """Store document chunks with authorization metadata in ChromaDB."""
    if not embedded_chunks:
        return 0

    ids, documents, embeddings, metadatas = [], [], [], []
    for chunk in embedded_chunks:
        ids.append(f"{chunk['document_id']}_{chunk['chunk_index']}")
        documents.append(chunk["content"])
        embeddings.append(chunk["embedding"])
        metadatas.append(
            {
                "document_id": int(chunk["document_id"]),
                "chunk_index": int(chunk["chunk_index"]),
                "country": str(chunk.get("country", "")),
                "allowed_role": str(chunk.get("allowed_role", "")),
                "title": str(chunk.get("title", "")),
                "file_name": str(chunk.get("file_name", "")),
                "page": int(chunk.get("page", 0)),
            }
        )

    # Remove old chunks for the same doc(s) before upsert to prevent stale chunks.
    doc_ids = sorted({int(c["document_id"]) for c in embedded_chunks})
    try:
        collection.delete(where={"document_id": {"$in": doc_ids}})
    except Exception:
        # Existing collection may not have document_id metadata for legacy entries.
        pass

    collection.upsert(
        ids=ids,
        documents=documents,
        embeddings=embeddings,
        metadatas=metadatas,
    )
    return len(ids)


def search_similar_chunks(
    query_embedding: list[float],
    allowed_document_ids: list[int],
    top_k: int = 5,
):
    """Search only documents the employee is authorized to access."""
    if not allowed_document_ids:
        return {"documents": [[]], "metadatas": [[]], "distances": [[]]}

    return collection.query(
        query_embeddings=[query_embedding],
        n_results=top_k,
        where={"document_id": {"$in": [int(i) for i in allowed_document_ids]}},
        include=["documents", "metadatas", "distances"],
    )


def delete_document_vectors(document_id: int):
    """Delete all vector chunks for a deactivated/removed document."""
    try:
        collection.delete(where={"document_id": int(document_id)})
    except Exception:
        pass
