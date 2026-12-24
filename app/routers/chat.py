import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import get_current_employee
from app.database.connection import get_db
from app.models.employee import Employee
from app.schemas.chat import (
    ChatRequest,
    ChatResponse,
    ChatSessionResponse,
)
from app.services import chat_history_service
from app.services.rag_service import answer_hr_question

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/chat", tags=["Chat"])


@router.post("/ask", response_model=ChatResponse)
def ask_hr_question(
    request: ChatRequest,
    db: Session = Depends(get_db),
    current_employee: Employee = Depends(get_current_employee),
):
    question = (request.question or "").strip()
    if len(question) < 2 or len(question) > 1000:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Question must be between 2 and 1000 characters",
        )

    session = chat_history_service.get_or_create_session(
        db, current_employee, request.session_id
    )
    try:
        result = answer_hr_question(
            db=db,
            employee=current_employee,
            question=question,
        )
        answer = result["answer"]
        sources = result["sources"]
    except Exception as error:
        # Never log the question, retrieved context, or raw exception text.
        logger.warning("Chat request failed (%s)", type(error).__name__)
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to process your question right now",
        )

    chat_history_service.add_message(
        db, current_employee, session, "user", question
    )
    chat_history_service.add_message(
        db, current_employee, session, "assistant", answer, sources
    )
    return {
        "session_id": session.id,
        "answer": answer,
        "sources": sources,
    }


@router.get("/sessions", response_model=list[ChatSessionResponse])
def get_my_chat_sessions(
    db: Session = Depends(get_db),
    current_employee: Employee = Depends(get_current_employee),
):
    sessions = chat_history_service.list_sessions(db, current_employee)
    return [chat_history_service.to_session_response(s) for s in sessions]


@router.delete("/sessions/{session_id}")
def delete_my_chat_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_employee: Employee = Depends(get_current_employee),
):
    deleted = chat_history_service.delete_session(db, current_employee, session_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Chat session not found")
    return {"message": "Chat session deleted", "session_id": session_id}


@router.delete("/history")
def clear_my_chat_history(
    db: Session = Depends(get_db),
    current_employee: Employee = Depends(get_current_employee),
):
    chat_history_service.clear_history(db, current_employee)
    return {"message": "Chat history cleared"}
