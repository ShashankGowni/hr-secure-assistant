from fastapi import FastAPI
from sqlalchemy import text
from app.database.connection import engine
from app.models.employee import Employee
from app.models.role import Role
from app.database.connection import Base, engine
from app.routers.auth import router as auth_router
from app.routers.chat import router as document_router
from app.routers.rag import router as rag_router

app = FastAPI(title="HR Secure Assistant")

Base.metadata.create_all(bind=engine)

app.include_router(document_router)
app.include_router(rag_router)
app.include_router(auth_router)

@app.get("/")
def home():
    return {"message": "HR Secure Assistant API is running"}

@app.get("/db-health")
def database_health():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return {"database": "Connected successfully"}
    except Exception as e:
        return {"database": "Connection failed", "error": str(e)}