from pydantic import BaseModel, EmailStr
from app.schemas.employee import EmployeeCreate, EmployeeResponse
from app.services.employee_service import create_employee

class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str