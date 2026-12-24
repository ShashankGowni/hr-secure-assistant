from sqlalchemy.orm import Session

from app.models.employee import Employee
from app.services.document_service import get_accessible_documents
from app.services.embedding_service import generate_query_embedding
from app.services.vector_store_service import search_similar_chunks


def retrieve_relevant_chunks(db: Session, employee: Employee, question: str, top_k: int = 5):
    """Authorized-only retrieval with post-filter defense-in-depth."""
    accessible_documents = get_accessible_documents(db, employee)
    if not accessible_documents:
        return []

    allowed_map = {
        doc.id: {
            "document_id": doc.id,
            "title": doc.title,
            "file_name": doc.file_name,
            "country": doc.country,
            "allowed_role": doc.allowed_role,
            "category": doc.category,
        }
        for doc in accessible_documents
    }
    allowed_document_ids = list(allowed_map.keys())
    query_embedding = generate_query_embedding(question)
    results = search_similar_chunks(
        query_embedding=query_embedding,
        allowed_document_ids=allowed_document_ids,
        top_k=top_k,
    )

    retrieved = []
    if results and results.get("documents"):
        for index, content in enumerate(results["documents"][0]):
            meta = (results.get("metadatas") or [[]])[0][index] or {}
            doc_id = meta.get("document_id")
            if doc_id not in allowed_map:
                # Defense-in-depth: never return chunks for unauthorized documents.
                continue
            merged_meta = {**meta, **allowed_map[doc_id]}
            distances = (results.get("distances") or [[]])[0]
            retrieved.append(
                {
                    "content": content,
                    "metadata": merged_meta,
                    "distance": distances[index] if index < len(distances) else None,
                }
            )
    return retrieved
