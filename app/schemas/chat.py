from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=1000)
    session_id: int | None = None


class ChatSource(BaseModel):
    document_id: int
    chunk_index: int
    title: str = ""
    file_name: str = ""
    page: int = 0
    country: str = ""
    allowed_role: str = ""


class ChatResponse(BaseModel):
    session_id: int
    answer: str
    sources: list[ChatSource] = Field(default_factory=list)


class ChatMessageResponse(BaseModel):
    id: int
    role: Literal["user", "assistant"]
    content: str
    sources: list[ChatSource] = Field(default_factory=list)
    created_at: datetime | None = None

    class Config:
        from_attributes = True


class ChatSessionResponse(BaseModel):
    id: int
    title: str
    created_at: datetime | None = None
    updated_at: datetime | None = None
    messages: list[ChatMessageResponse] = Field(default_factory=list)

    class Config:
        from_attributes = True
