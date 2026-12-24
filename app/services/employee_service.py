from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.employee import Employee
from app.models.role import Role
from app.schemas.employee import EmployeeCreate


def create_employee(db: Session, employee_data: EmployeeCreate):
    role = db.query(Role).filter(Role.id == employee_data.role_id).first()
    if not role:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid role_id")

    email_n = (employee_data.email or "").strip().lower()
    employee_id_n = (employee_data.employee_id or "").strip()
    if not email_n or not employee_id_n or len(employee_data.password) < 8:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Valid email, employee_id and password of at least 8 characters are required",
        )

    existing = db.query(Employee).filter(
        (Employee.email == email_n) | (Employee.employee_id == employee_id_n)
    ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Employee with same email or employee_id already exists",
        )

    employee = Employee(
        employee_id=employee_id_n,
        name=(employee_data.name or "").strip(),
        email=email_n,
        password_hash=hash_password(employee_data.password),
        role_id=employee_data.role_id,
        country=(employee_data.country or "").strip().upper(),
        is_active=True,
    )
    db.add(employee)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Employee with same email or employee_id already exists",
        )
    db.refresh(employee)
    return employee
