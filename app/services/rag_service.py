from sqlalchemy.orm import Session

from app.models.employee import Employee
from app.services.retrieval_service import retrieve_relevant_chunks
from app.services.llm_service import generate_answer

NOT_FOUND_ANSWER = (
    "I couldn't find relevant information in the HR policies available to you."
)


def _deduplicate_sources(sources: list[dict]) -> list[dict]:
    seen = set()
    unique = []
    for src in sources:
        key = (src.get("document_id"), src.get("chunk_index"))
        if key not in seen:
            seen.add(key)
            unique.append(src)
    return unique


def answer_hr_question(db: Session, employee: Employee, question: str):
    """Grounded RAG answer strictly scoped to authorized documents."""
    retrieved_chunks = retrieve_relevant_chunks(db=db, employee=employee, question=question, top_k=5)
    if not retrieved_chunks:
        return {"answer": NOT_FOUND_ANSWER, "sources": []}

    # Numbered, delimited context reduces prompt-injection leakage risk.
    context_blocks = []
    sources = []
    for idx, chunk in enumerate(retrieved_chunks, start=1):
        meta = chunk["metadata"]
        context_blocks.append(
            f"[SOURCE {idx} | document_id={meta.get('document_id')} | "
            f"title={meta.get('title', '')} | page={meta.get('page', 0)}]\n"
            f"{chunk['content']}\n[/SOURCE {idx}]"
        )
        sources.append(
            {
                "document_id": meta.get("document_id"),
                "chunk_index": meta.get("chunk_index"),
                "title": meta.get("title", ""),
                "file_name": meta.get("file_name", ""),
                "page": meta.get("page", 0),
                "country": meta.get("country", ""),
                "allowed_role": meta.get("allowed_role", ""),
            }
        )

    context = "\n\n".join(context_blocks)
    answer = generate_answer(question=question, context=context)
    return {"answer": answer, "sources": _deduplicate_sources(sources)}
