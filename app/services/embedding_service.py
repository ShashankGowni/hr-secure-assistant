"""Embedding backend: lazy local sentence-transformers or low-RAM Gemini embeddings."""

import logging

from google import genai
from google.genai import types

from app.core.config import settings

logger = logging.getLogger(__name__)

_local_model = None
_gemini_client = None


def _get_local_model():
    global _local_model
    if _local_model is None:
        # Imported lazily so startup (and Gemini-backend deployments) never load torch.
        from sentence_transformers import SentenceTransformer

        _local_model = SentenceTransformer("all-MiniLM-L6-v2")
    return _local_model


def _get_gemini_client():
    global _gemini_client
    if _gemini_client is None:
        _gemini_client = genai.Client(api_key=settings.GEMINI_API_KEY)
    return _gemini_client


def _gemini_embed(texts: list[str], task_type: str) -> list[list[float]]:
    if not texts:
        return []
    response = _get_gemini_client().models.embed_content(
        model=settings.GEMINI_EMBEDDING_MODEL,
        contents=texts,
        config=types.EmbedContentConfig(task_type=task_type),
    )
    return [list(item.values) for item in (response.embeddings or [])]


def generate_embeddings(chunks: list[dict]) -> list[dict]:
    """Attach an embedding vector to each chunk."""
    if not chunks:
        return []

    texts = [chunk["content"] for chunk in chunks]
    if settings.EMBEDDING_BACKEND.strip().lower() == "gemini":
        vectors = _gemini_embed(texts, "RETRIEVAL_DOCUMENT")
    else:
        raw = _get_local_model().encode(
            texts,
            convert_to_numpy=True,
            normalize_embeddings=True,
        )
        vectors = [v.tolist() if hasattr(v, "tolist") else list(v) for v in raw]

    return [
        {**chunk, "embedding": vector}
        for chunk, vector in zip(chunks, vectors)
    ]


def generate_query_embedding(question: str) -> list[float]:
    """Embed an employee question with the same backend used for documents."""
    if settings.EMBEDDING_BACKEND.strip().lower() == "gemini":
        vectors = _gemini_embed([question], "RETRIEVAL_QUERY")
        return vectors[0] if vectors else []
    vector = _get_local_model().encode(
        question,
        convert_to_numpy=True,
        normalize_embeddings=True,
    )
    return vector.tolist() if hasattr(vector, "tolist") else list(vector)
