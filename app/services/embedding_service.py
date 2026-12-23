
from sentence_transformers import SentenceTransformer


# Load the embedding model
model = SentenceTransformer("all-MiniLM-L6-v2")


def generate_embeddings(chunks: list[dict]):
    """
    Generate embeddings for document chunks.
    """

    if not chunks:
        return []

    # Extract text from each chunk
    texts = [
        chunk["content"]
        for chunk in chunks
    ]

    # Convert text into numerical vectors
    embeddings = model.encode(
        texts,
        convert_to_numpy=True,
        normalize_embeddings=True
    )

    # Attach embeddings to their original chunks
    embedded_chunks = []

    for chunk, embedding in zip(chunks, embeddings):
        embedded_chunks.append({
            **chunk,
            "embedding": embedding.tolist()
        })

    return embedded_chunks


def generate_query_embedding(question: str):
    """
    Convert an employee's question into an embedding.
    """

    embedding = model.encode(
        question,
        convert_to_numpy=True,
        normalize_embeddings=True
    )

    return embedding.tolist()

