
from sqlalchemy.orm import Session

from app.models.employee import Employee
from app.services.retrieval_service import retrieve_relevant_chunks
from app.services.llm_service import generate_answer


def answer_hr_question(
    db: Session,
    employee: Employee,
    question: str
):
    # Step 1: Retrieve policy chunks the employee is allowed to access
    retrieved_chunks = retrieve_relevant_chunks(
        db=db,
        employee=employee,
        question=question,
        top_k=5
    )

    # Step 2: Handle cases where no relevant policy is found
    if not retrieved_chunks:
        return {
            "answer": "I couldn't find relevant information in the HR policies available to you.",
            "sources": []
        }

    # Step 3: Combine retrieved chunks into context for Gemini
    context = "\n\n".join(
        chunk["content"]
        for chunk in retrieved_chunks
    )

    # Step 4: Generate an answer using Gemini
    answer = generate_answer(
        question=question,
        context=context
    )

    # Step 5: Return the answer and its source references
    sources = [
        {
            "document_id": chunk["metadata"]["document_id"],
            "chunk_index": chunk["metadata"]["chunk_index"]
        }
        for chunk in retrieved_chunks
    ]

    return {
        "answer": answer,
        "sources": sources
    }
