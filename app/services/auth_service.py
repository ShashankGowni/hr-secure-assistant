from sqlalchemy.orm import Session

from app.models.employee import Employee
from app.models.role import Role
from app.core.security import verify_password, create_access_token


def authenticate_employee(db: Session, email: str, password: str):
    """Authenticate by email (OAuth2 username field carries email)."""
    normalized_email = (email or "").strip().lower()
    employee = db.query(Employee).filter(Employee.email == normalized_email).first()
    if not employee or not employee.is_active:
        return None
    if not verify_password(password, employee.password_hash):
        return None

    role = db.query(Role).filter(Role.id == employee.role_id).first()
    role_name = role.name if role else None
    return create_access_token(
        {
            "sub": str(employee.id),
            "role_id": employee.role_id,
            "role": role_name,
            "country": employee.country,
        }
    )
