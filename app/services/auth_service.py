from sqlalchemy.orm import Session
from app.models.employee import Employee
from app.core.security import verify_password, create_access_token


def authenticate_employee(db: Session, email: str, password: str):
    employee = db.query(Employee).filter(
        Employee.email == email
    ).first()

    if not employee:
        return None

    if not employee.is_active:
        return None

    if not verify_password(password, employee.password_hash):
        return None

    token = create_access_token({
        "sub": str(employee.id),
        "role": employee.role_id,
        "country": employee.country
    })

    return token