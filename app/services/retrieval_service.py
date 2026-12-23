
from sqlalchemy.orm import Session

from app.models.employee import Employee
from app.services.document_service import get_accessible_documents
from app.services.embedding_service import generate_query_embedding
from app.services.vector_store_service import search_similar_chunks


def retrieve_relevant_chunks(
    db: Session,
    employee: Employee,
    question: str,
    top_k: int = 5
):
    # Step 1: Get documents accessible to this employee
    accessible_documents = get_accessible_documents(
        db,
        employee
    )

    if not accessible_documents:
        return []

    # Step 2: Get authorized document IDs from PostgreSQL
    allowed_document_ids = [
        document.id
        for document in accessible_documents
    ]

    # Step 3: Convert employee question into an embedding
    query_embedding = generate_query_embedding(question)

    # Step 4: Search only authorized documents in ChromaDB
    results = search_similar_chunks(
        query_embedding=query_embedding,
        allowed_document_ids=allowed_document_ids,
        top_k=top_k
    )

    # Step 5: Prepare search results
    retrieved_chunks = []

    if results and results.get("documents"):
        for index, content in enumerate(results["documents"][0]):
            retrieved_chunks.append({
                "content": content,
                "metadata": results["metadatas"][0][index],
                "distance": results["distances"][0][index]
            })

    return retrieved_chunks
