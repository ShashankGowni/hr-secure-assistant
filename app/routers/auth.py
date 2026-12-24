from fastapi import APIRouter, Depends, HTTPException, status, Form
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.schemas.auth import TokenResponse
from app.schemas.employee import EmployeeCreate, EmployeeResponse
from app.services.auth_service import authenticate_employee
from app.services.employee_service import create_employee
from app.core.security import get_current_employee, require_roles
from app.models.employee import Employee

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login", response_model=TokenResponse)
def login(
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    token = authenticate_employee(db, username, password)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    return {"access_token": token, "token_type": "bearer"}


@router.post(
    "/register",
    response_model=EmployeeResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_employee(
    employee_data: EmployeeCreate,
    db: Session = Depends(get_db),
    _: Employee = Depends(require_roles("HR")),
):
    """HR-only employee provisioning. Prevents public/privileged self-registration."""
    return create_employee(db, employee_data)


@router.get("/me", response_model=EmployeeResponse)
def get_my_profile(current_employee: Employee = Depends(get_current_employee)):
    return current_employee


@router.get("/hr-dashboard")
def hr_dashboard(current_employee: Employee = Depends(require_roles("HR"))):
    return {
        "message": "Welcome to HR Dashboard",
        "employee_name": current_employee.name,
        "role": "HR",
    }
