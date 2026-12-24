"""Employee-isolated chat history persistence."""

import json

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.chat import ChatMessage, ChatSession
from app.models.employee import Employee


def _serialize_sources(sources: list[dict] | None) -> str | None:
    if not sources:
        return None
    allowed_keys = {
        "document_id",
        "chunk_index",
        "title",
        "file_name",
        "page",
        "country",
        "allowed_role",
    }
    clean = [
        {k: v for k, v in src.items() if k in allowed_keys}
        for src in sources
        if isinstance(src, dict)
    ]
    return json.dumps(clean) if clean else None


def _deserialize_sources(raw: str | None) -> list[dict]:
    if not raw:
        return []
    try:
        data = json.loads(raw)
        return data if isinstance(data, list) else []
    except (ValueError, TypeError):
        return []


def get_or_create_session(
    db: Session, employee: Employee, session_id: int | None = None
) -> ChatSession:
    if session_id is not None:
        session = (
            db.query(ChatSession)
            .filter(
                ChatSession.id == session_id,
                ChatSession.employee_id == employee.id,
            )
            .first()
        )
        if not session:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Chat session not found",
            )
        return session

    session = ChatSession(employee_id=employee.id, title="HR Policy Chat")
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def add_message(
    db: Session,
    employee: Employee,
    session: ChatSession,
    role: str,
    content: str,
    sources: list[dict] | None = None,
) -> ChatMessage:
    message = ChatMessage(
        session_id=session.id,
        employee_id=employee.id,
        role=role,
        content=content,
        sources_json=_serialize_sources(sources),
    )
    db.add(message)
    db.commit()
    db.refresh(message)
    return message


def list_sessions(db: Session, employee: Employee) -> list[ChatSession]:
    """Only return sessions owned by this employee."""
    return (
        db.query(ChatSession)
        .filter(ChatSession.employee_id == employee.id)
        .order_by(ChatSession.updated_at.desc(), ChatSession.id.desc())
        .all()
    )


def delete_session(db: Session, employee: Employee, session_id: int) -> bool:
    session = (
        db.query(ChatSession)
        .filter(
            ChatSession.id == session_id,
            ChatSession.employee_id == employee.id,
        )
        .first()
    )
    if not session:
        return False
    db.delete(session)  # cascade deletes messages
    db.commit()
    return True


def clear_history(db: Session, employee: Employee) -> int:
    messages_deleted = (
        db.query(ChatMessage)
        .filter(ChatMessage.employee_id == employee.id)
        .delete(synchronize_session=False)
    )
    sessions_deleted = (
        db.query(ChatSession)
        .filter(ChatSession.employee_id == employee.id)
        .delete(synchronize_session=False)
    )
    db.commit()
    return sessions_deleted or messages_deleted


def to_session_response(session: ChatSession) -> dict:
    return {
        "id": session.id,
        "title": session.title,
        "created_at": session.created_at,
        "updated_at": session.updated_at,
        "messages": [
            {
                "id": msg.id,
                "role": msg.role,
                "content": msg.content,
                "sources": _deserialize_sources(msg.sources_json),
                "created_at": msg.created_at,
            }
            for msg in session.messages
            if msg.employee_id == session.employee_id
        ],
    }
