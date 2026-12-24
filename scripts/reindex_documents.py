"""Rebuild the Chroma index from active DB documents whose PDFs exist on disk.

Does NOT modify PostgreSQL rows. Clears stale/legacy Chroma chunks first, then
ingests only documents with a readable PDF, attaching full access metadata.

Usage:
    python scripts/reindex_documents.py --dry-run
    python scripts/reindex_documents.py
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv

load_dotenv()

# Must be set before importing vector_store_service (client created at import).
os.environ.setdefault("CHROMA_PATH", "./chroma_db")
os.environ.setdefault("DOCUMENTS_DIR", os.path.join("data", "documents"))

from app.database.connection import SessionLocal  # noqa: E402
from app.models.document import Document  # noqa: E402
from app.services import vector_store_service  # noqa: E402
from app.services.ingestion_service import ingest_document  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    doc_dir = os.environ["DOCUMENTS_DIR"]
    chroma_path = os.environ["CHROMA_PATH"]
    print(f"Documents dir : {doc_dir}")
    print(f"Chroma path   : {chroma_path}")
    print(f"Mode          : {'DRY RUN' if args.dry_run else 'REINDEX'}\n")

    db = SessionLocal()
    try:
        docs = db.query(Document).filter(Document.is_active == True).order_by(Document.id).all()  # noqa: E712
        present, missing = [], []
        for doc in docs:
            path = os.path.join(doc_dir, os.path.basename(doc.file_name or ""))
            (present if os.path.isfile(path) else missing).append((doc, path))

        print(f"Active DB documents : {len(docs)}")
        print(f"PDFs found          : {len(present)}")
        print(f"PDFs missing        : {len(missing)}")
        for doc, path in missing:
            print(f"  [SKIP] doc {doc.id} ({doc.country}/{doc.allowed_role}): missing {os.path.basename(path)}")
        print()

        if args.dry_run:
            print("Dry run complete; Chroma untouched.")
            return 0

        # Clear legacy chunks so only authorized, full-metadata vectors remain.
        try:
            vector_store_service.client.delete_collection(vector_store_service.COLLECTION_NAME)
        except Exception:
            pass
        vector_store_service.collection = vector_store_service.client.get_or_create_collection(
            name=vector_store_service.COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )
        print("Cleared legacy Chroma chunks.")

        total = 0
        for doc, path in present:
            result = ingest_document(
                path,
                doc.id,
                title=doc.title,
                file_name=doc.file_name,
                country=doc.country,
                allowed_role=doc.allowed_role,
            )
            total += result["stored_chunks"]
            print(f"  [OK] doc {doc.id:2d} ({doc.country}/{doc.allowed_role}) -> {result['stored_chunks']} chunks")

        print(f"\nReindex complete: {len(present)} documents, {total} chunks.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
