from sqlalchemy.orm import Session
from app.models.employee import Employee
from app.schemas.employee import EmployeeCreate
from app.core.security import hash_password


def create_employee(db: Session, employee_data: EmployeeCreate):

    employee = Employee(
        employee_id=employee_data.employee_id,
        name=employee_data.name,
        email=employee_data.email,
        password_hash=hash_password(employee_data.password),
        role_id=employee_data.role_id,
        country=employee_data.country
    )

    db.add(employee)
    db.commit()
    db.refresh(employee)

    return employee