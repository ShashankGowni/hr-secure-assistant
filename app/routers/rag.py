
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.core.security import get_current_employee
from app.models.employee import Employee
from app.schemas.chat import ChatRequest
from app.services.rag_service import answer_hr_question


router = APIRouter(
    prefix="/chat",
    tags=["Chat"]
)


@router.post("/ask")
def ask_hr_question(
    request: ChatRequest,
    db: Session = Depends(get_db),
    current_employee: Employee = Depends(get_current_employee)
):
    return answer_hr_question(
        db=db,
        employee=current_employee,
        question=request.question
    )
