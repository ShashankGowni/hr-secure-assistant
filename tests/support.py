"""Test harness: in-memory DB + lightweight vector/embedding stubs (no external services)."""

import hashlib
import os
import sys
import types

# Dummy settings so tests (and CI) never need real .env secrets.
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("SECRET_KEY", "test-only-secret-not-for-production")
os.environ.setdefault("GEMINI_API_KEY", "test-only-gemini-key")

# Install stubs unconditionally BEFORE importing any app service that creates
# Chroma or loads models, regardless of test module import order.
class _FakeVector:
    def __init__(self, text):
        digest = hashlib.sha256(str(text).encode("utf-8")).digest()
        self._values = [b / 255.0 for b in digest[:8]]

    def tolist(self):
        return self._values


class _FakeSentenceTransformer:
    def __init__(self, *args, **kwargs):
        pass

    def encode(self, texts, **kwargs):
        if isinstance(texts, str):
            return _FakeVector(texts)
        return [_FakeVector(t) for t in texts]


st_module = types.ModuleType("sentence_transformers")
st_module.SentenceTransformer = _FakeSentenceTransformer
sys.modules["sentence_transformers"] = st_module


class _FakeCollection:
    def __init__(self):
        self.records = {}

    def upsert(self, ids, documents, embeddings, metadatas):
        for i, doc_id in enumerate(ids):
            self.records[doc_id] = {
                "id": doc_id,
                "document": documents[i],
                "embedding": embeddings[i],
                "metadata": metadatas[i],
            }

    def delete(self, where):
        clause = (where or {}).get("document_id")
        allowed = clause.get("$in") if isinstance(clause, dict) else None
        scalar = clause if not isinstance(clause, dict) else None
        for rid, rec in list(self.records.items()):
            if (allowed is not None and rec["metadata"].get("document_id") in allowed) or (
                scalar is not None and rec["metadata"].get("document_id") == scalar
            ):
                self.records.pop(rid, None)

    def query(self, query_embeddings, n_results=5, where=None, include=None):
        clause = (where or {}).get("document_id")
        allowed = clause.get("$in") if isinstance(clause, dict) else None
        matches = [
            rec
            for rec in self.records.values()
            if allowed is None or rec["metadata"].get("document_id") in allowed
        ]

        def distance(rec):
            q = query_embeddings[0]
            e = rec["embedding"]
            dot = sum(a * b for a, b in zip(q, e))
            qn = sum(a * a for a in q) ** 0.5 or 1.0
            en = sum(b * b for b in e) ** 0.5 or 1.0
            return 1.0 - dot / (qn * en)

        matches.sort(key=distance)
        matches = matches[:n_results]
        return {
            "documents": [[m["document"] for m in matches]],
            "metadatas": [[m["metadata"] for m in matches]],
            "distances": [[distance(m) for m in matches]],
        }


class _FakePersistentClient:
    def __init__(self, path=None):
        self._collections = {}

    def get_or_create_collection(self, name, metadata=None):
        return self._collections.setdefault(name, _FakeCollection())

    def delete_collection(self, name):
        self._collections.pop(name, None)


chroma_module = types.ModuleType("chromadb")
chroma_module.PersistentClient = _FakePersistentClient
sys.modules["chromadb"] = chroma_module


from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import create_access_token
from app.database.connection import Base, get_db
from app.models.chat import ChatMessage, ChatSession  # noqa: F401
from app.models.document import Document  # noqa: F401
from app.models.employee import Employee  # noqa: F401
from app.models.role import Role  # noqa: F401
from app.routers.auth import router as auth_router
from app.routers.chat import router as chat_router
from app.routers.documents import router as documents_router
from app.services import vector_store_service


def make_pdf_bytes(text: str = "HR policy sample content.") -> bytes:
    """Return a minimal valid PDF containing a single text line."""
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode("latin-1")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{index} 0 obj\n".encode() + body + b"\nendobj\n"
    xref_pos = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode()
    out += b"0000000000 65535 f \n"
    for offset in offsets[1:]:
        out += f"{offset:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode()
    return bytes(out)


def build_test_environment():
    """Create isolated in-memory DB and TestClient with seeded roles/employees."""
    vector_store_service.collection = vector_store_service.client.get_or_create_collection(
        "hr_documents", metadata={"hnsw:space": "cosine"}
    )
    vector_store_service.collection.records.clear()

    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    db = Session()

    hr = Role(name="HR")
    manager = Role(name="Manager")
    employee = Role(name="Employee")
    db.add_all([hr, manager, employee])
    db.commit()

    users = {
        "india_employee": Employee(
            employee_id="IND-EMP-1", name="India Employee", email="india.emp@example.com",
            password_hash="x", role_id=employee.id, country="INDIA",
        ),
        "usa_employee": Employee(
            employee_id="USA-EMP-1", name="USA Employee", email="usa.emp@example.com",
            password_hash="x", role_id=employee.id, country="USA",
        ),
        "india_manager": Employee(
            employee_id="IND-MGR-1", name="India Manager", email="india.mgr@example.com",
            password_hash="x", role_id=manager.id, country="INDIA",
        ),
        "india_hr": Employee(
            employee_id="IND-HR-1", name="India HR", email="india.hr@example.com",
            password_hash="x", role_id=hr.id, country="INDIA",
        ),
    }
    db.add_all(users.values())
    db.commit()
    for u in users.values():
        db.refresh(u)

    def override_get_db():
        yield db

    app = FastAPI()
    app.dependency_overrides[get_db] = override_get_db
    app.include_router(auth_router)
    app.include_router(documents_router)
    app.include_router(chat_router)
    client = TestClient(app)

    tokens = {
        key: create_access_token({"sub": str(user.id), "country": user.country})
        for key, user in users.items()
    }
    return client, db, tokens, users
