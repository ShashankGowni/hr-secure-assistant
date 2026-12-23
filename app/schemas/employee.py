from pydantic import BaseModel, EmailStr


class EmployeeCreate(BaseModel):
    employee_id: str
    name: str
    email: EmailStr
    password: str
    role_id: int
    country: str


class EmployeeResponse(BaseModel):
    id: int
    employee_id: str
    name: str
    email: EmailStr
    role_id: int
    country: str
    is_active: bool

    class Config:
        from_attributes = True