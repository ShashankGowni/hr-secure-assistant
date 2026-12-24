import os
import tempfile
import unittest
from unittest.mock import patch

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
