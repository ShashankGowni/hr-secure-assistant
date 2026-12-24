from fastapi import FastAPI
from sqlalchemy import text

from app.core.logging_config import configure_logging
from app.database.connection import Base, engine
# Import models so metadata is registered before table creation.
from app.models.employee import Employee  # noqa: F401
from app.models.role import Role  # noqa: F401
from app.models.document import Document  # noqa: F401
from app.models.chat import ChatMessage, ChatSession  # noqa: F401

from app.routers.auth import router as auth_router
from app.routers.documents import router as documents_router
from app.routers.chat import router as chat_router

configure_logging()

app = FastAPI(title="HR Secure Assistant")

# TODO(phase-2+): replace with migrations (Alembic). Kept for current local-dev flow.
Base.metadata.create_all(bind=engine)

app.include_router(auth_router)
app.include_router(documents_router)
app.include_router(chat_router)


@app.get("/")
def home():
    return {"message": "HR Secure Assistant API is running"}


@app.get("/db-health")
def database_health():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return {"database": "Connected successfully"}
    except Exception:
        # Avoid leaking internal DB errors.
        return {"database": "Connection failed"}
