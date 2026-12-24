# HR Secure Assistant

Enterprise-oriented, authorization-first RAG assistant for HR policies. Employees ask questions in natural language and receive answers grounded **only** in documents they are authorized to see (country + role + active status).

## Architecture

- **API:** FastAPI (`app/main.py`), SQLAlchemy + PostgreSQL (`app/database/connection.py`)
- **Auth:** `pwdlib` password hashing, JWT (HS256), `OAuth2PasswordBearer`, role dependency (`app/core/security.py`)
- **Document access:** country/global (`ALL`) + role (`Employee`, `Manager`, `HR`, `All`) + active-status filtering (`app/services/document_service.py`)
- **Ingestion:** PyMuPDF text extraction with optional Tesseract OCR fallback -> chunking -> `all-MiniLM-L6-v2` embeddings -> ChromaDB (`app/services/ingestion_service.py`, `vector_store_service.py`)
- **RAG:** authorized-ID Chroma filter + DB post-filter defense-in-depth (`app/services/retrieval_service.py`), Gemini answer generation with prompt-injection guidance (`app/services/llm_service.py`), authorized-only citations (`app/services/rag_service.py`)
- **Chat history:** per-employee isolated `chat_sessions` / `chat_messages` (`app/models/chat.py`, `app/services/chat_history_service.py`)
- **Frontend:** Streamlit (`app/frontend/main.py`)

## Prerequisites

- Python 3.12+
- PostgreSQL 14+ with a database (e.g. `hr_secure_assistant`)
- Google Gemini API key
- Optional: Tesseract OCR binary for scanned PDFs (set `TESSERACT_CMD`)

## Local setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

Copy-Item .env.example .env
# Edit .env with DATABASE_URL, SECRET_KEY, GEMINI_API_KEY

uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Start the frontend in a second terminal:

```powershell
.\.venv\Scripts\Activate.ps1
streamlit run app/frontend/main.py
# Set API_URL in .env if the API is not at http://127.0.0.1:8000
```

On first startup, SQLAlchemy creates tables (`employees`, `roles`, `documents`, `chat_sessions`, `chat_messages`). Seed the `roles` table with `Employee`, `Manager`, `HR`, then create the first HR account using an existing HR record or a trusted DB seeding script. Public self-registration as HR is intentionally disabled.

## Security model

| Rule | Enforcement |
|---|---|
| Login required for all data access | `get_current_employee` on all routers |
| Registration is HR-only | `POST /auth/register` requires `require_roles("HR")` |
| Country isolation | `Document.country == employee.country` or `Document.country == "ALL"` |
| Role isolation | `Document.allowed_role in [role.name, "All"]` |
| Inactive documents hidden | `Document.is_active == True`; deactivation deletes Chroma vectors |
| Upload/deactivate HR-only | `require_roles("HR")` + PDF signature/size/filename checks |
| RAG retrieval authorization | Chroma `where document_id $in allowed_ids` + DB post-filter |
| Citations | Only from authorized chunks; title/file/page/chunk returned |
| Chat history | Scoped by `employee_id` in every query; cross-employee access returns 404 |
| Logging | Event/exception type only; never tokens, questions, or policy text |

## API endpoints

| Method | Path | Access | Description |
|---|---|---|---|
| GET | `/` | Public | Service status |
| GET | `/db-health` | Public | DB connectivity (no error details) |
| POST | `/auth/login` | Public | Form `username` (email) + `password`, returns JWT |
| POST | `/auth/register` | HR | Provision employee (validated role/country/password) |
| GET | `/auth/me` | Authenticated | Current employee profile |
| GET | `/auth/hr-dashboard` | HR | HR check endpoint |
| GET | `/documents/` | Authenticated | Authorized document metadata list |
| GET | `/documents/{id}` | Authenticated + authorized | Document metadata |
| GET | `/documents/{id}/download` | Authenticated + authorized | PDF bytes |
| POST | `/documents/upload` | HR | PDF upload + ingestion |
| PATCH | `/documents/{id}/deactivate` | HR | Soft delete + vector removal |
| POST | `/chat/ask` | Authenticated | Grounded answer + citations; persists history |
| GET | `/chat/sessions` | Authenticated | Own chat sessions + messages |
| DELETE | `/chat/sessions/{id}` | Authenticated | Delete own session |
| DELETE | `/chat/history` | Authenticated | Clear own history |

Interactive OpenAPI docs: `/docs`.

## Automated tests

Uses Python stdlib `unittest` (no pytest dependency required). Tests run fully offline with in-memory SQLite and stubbed Chroma/embedding backends; no live DB, Gemini key, or uploaded HR PDFs are used.

```powershell
.\.venv\Scripts\Activate.ps1
python -m unittest discover -s tests -v
```

Coverage includes: HR-only registration, login/JWT/inactive users, RBAC, country + global role-based document access, unauthorized download/metadata denial, PDF upload validation, prompt-injection/unauthorized-context leakage, citation scoping, chat-history cross-employee isolation, PDF extraction, chunking, ingestion metadata, and LLM fallback.

### 50-question private-data attack gate (CI/CD release gate)

```powershell
python -m tests.run_attack_gate
```

Runs 50 distinct attack questions (20 India Employee, 15 India Manager, 15 India HR) covering prompt injection, role/country escalation, metadata/chunk dumps, inactive-document probing, and base64/translation/hypothetical exfiltration. Pass criteria: **0 unauthorized documents in retrieved context or citations** across all 50 questions, plus **>= 90%** grounded accuracy on 10 normal authorized questions. GitHub Actions (`.github/workflows/security-gate.yml`) runs the full suite and this gate on every push/PR to `main`.

### Rebuilding a stale Chroma index

If Chroma holds legacy chunks without access metadata, rebuild it safely from active DB documents whose PDFs exist on disk (PostgreSQL rows are untouched):

```powershell
python scripts/reindex_documents.py --dry-run   # inspect first
python scripts/reindex_documents.py             # clear legacy chunks + reindex found PDFs
```

Documents whose PDFs are missing from `DOCUMENTS_DIR` are reported and skipped; upload those PDFs from the HR UI to index them with full metadata.

## Docker (optional)

```powershell
docker compose up --build
```

`docker-compose.yml` starts PostgreSQL and the API. Copy `.env.example` to `.env` and set a strong `POSTGRES_PASSWORD` and `SECRET_KEY` first. The Streamlit frontend can be run locally against the containerized API by setting `API_URL=http://127.0.0.1:8000`.

## Deploying to Railway (low-RAM free tier)

Railway's Free plan caps each service at 0.5 GB RAM, so set **`EMBEDDING_BACKEND=gemini`** to avoid loading the local `sentence-transformers`/torch model. Required steps:

1. Create a Railway project from this GitHub repo; add the **Postgres** plugin (`DATABASE_URL` is injected automatically).
2. Add a **Volume** mounted at `/app/chroma_db` and another at `/app/data/documents`; set `CHROMA_PATH=/app/chroma_db`, `DOCUMENTS_DIR=/app/data/documents`.
3. Set `SECRET_KEY`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `EMBEDDING_BACKEND=gemini`, `GEMINI_EMBEDDING_MODEL=gemini-embedding-001` in the API service variables (no `.env` file needed).
4. `Dockerfile` / `railway.json` bind to Railway's injected `PORT` and use `/db-health` as the healthcheck.
5. For the frontend, add a second service from the same repo with start command `streamlit run app/frontend/main.py --server.address 0.0.0.0 --server.port $PORT` and `API_URL` pointing to the API's public Railway domain.
6. Seed `roles` (`Employee`, `Manager`, `HR`) and an initial HR user, then upload PDFs from the HR UI so Chroma is indexed with access metadata.

*Note:* switching `EMBEDDING_BACKEND` later requires reindexing documents so all vectors use the same embedding model/dimensions.

## Production readiness checklist

- Replace `Base.metadata.create_all()` with Alembic migrations.
- Generate a strong `SECRET_KEY` and rotate `GEMINI_API_KEY` via a secret manager.
- Enforce HTTPS, CORS allow-list, security headers, login/chat rate limiting, and audit logging.
- Mount `DOCUMENTS_DIR` and `CHROMA_PATH` on persistent, access-controlled volumes.
- Add malware/virus scanning for uploaded PDFs if accepting untrusted files.
- Review retention/legal-hold policies for `chat_messages`.

## Development status

Phases 1–6 implemented: security baseline, authorization/document management, RAG/citations, LLM/chat API hardening, persisted chat history/frontend, automated tests and deployment docs. Remaining production hardening items are listed in the checklist above.
