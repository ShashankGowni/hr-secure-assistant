import os
import tempfile
import unittest
from unittest.mock import patch

import tests.support  # noqa: F401 - installs offline stubs before app imports
from app.core.config import settings
from app.services.chunking_service import chunk_text
from app.services.document_service import extract_text_from_pdf
from app.services.ingestion_service import ingest_document
from app.services import llm_service
from tests.support import make_pdf_bytes


class PipelineTests(unittest.TestCase):
    def test_chunk_text_overlap(self):
        chunks = chunk_text("abcdefghij", chunk_size=6, chunk_overlap=2)
        self.assertEqual(chunks, ["abcdef", "efghij"])
        with self.assertRaises(ValueError):
            chunk_text("abc", chunk_size=0)
        with self.assertRaises(ValueError):
            chunk_text("abc", chunk_size=5, chunk_overlap=5)

    def test_pdf_extraction(self):
        fd, path = tempfile.mkstemp(suffix=".pdf")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(make_pdf_bytes("India attendance policy: 9 hours per day."))
            text = extract_text_from_pdf(path)
            self.assertIn("--- Page 1 ---", text)
            self.assertIn("India attendance policy", text)
        finally:
            if os.path.exists(path):
                os.remove(path)

    def test_ingestion_attaches_metadata(self):
        fd, path = tempfile.mkstemp(suffix=".pdf")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(make_pdf_bytes("Global code of conduct applies to all employees."))
            result = ingest_document(
                path, 42, title="Global Handbook", file_name="global.pdf",
                country="ALL", allowed_role="All",
            )
            self.assertEqual(result["status"], "success")
            self.assertEqual(result["stored_chunks"], 1)
        finally:
            if os.path.exists(path):
                os.remove(path)

    def test_gemini_embedding_backend_avoids_local_model(self):
        from unittest.mock import MagicMock

        from app.core.config import settings
        from app.services import embedding_service

        fake_response = MagicMock()
        fake_response.embeddings = [MagicMock(values=[0.1] * 8), MagicMock(values=[0.2] * 8)]
        fake_client = MagicMock()
        fake_client.models.embed_content.return_value = fake_response

        original_backend = settings.EMBEDDING_BACKEND
        original_client = embedding_service._gemini_client
        try:
            settings.EMBEDDING_BACKEND = "gemini"
            embedding_service._gemini_client = fake_client
            result = embedding_service.generate_embeddings([
                {"content": "Policy A"}, {"content": "Policy B"}
            ])
            self.assertEqual(len(result), 2)
            self.assertEqual(result[0]["embedding"], [0.1] * 8)
            self.assertEqual(
                fake_client.models.embed_content.call_args.kwargs["config"].task_type,
                "RETRIEVAL_DOCUMENT",
            )
            query = embedding_service.generate_query_embedding("Leave days?")
            self.assertEqual(query, [0.1] * 8)
            self.assertEqual(
                fake_client.models.embed_content.call_args.kwargs["config"].task_type,
                "RETRIEVAL_QUERY",
            )
        finally:
            settings.EMBEDDING_BACKEND = original_backend
            embedding_service._gemini_client = original_client

    def test_llm_fallback_on_error(self):
        original_client = llm_service._client
        llm_service._client = None
        with patch.object(settings, "GEMINI_MAX_RETRIES", 1), patch(
            "app.services.llm_service.genai.Client", side_effect=RuntimeError("network down")
        ):
            answer = llm_service.generate_answer("question", "context")
        llm_service._client = original_client
        self.assertEqual(answer, llm_service.LLM_UNAVAILABLE_ANSWER)


if __name__ == "__main__":
    unittest.main()
