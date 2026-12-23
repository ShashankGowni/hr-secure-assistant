
import chromadb

# Create persistent ChromaDB storage
client = chromadb.PersistentClient(
    path="./chroma_db"
)

# Create or connect to HR document collection
collection = client.get_or_create_collection(
    name="hr_documents",
    metadata={"hnsw:space": "cosine"}
)


def store_embeddings(embedded_chunks: list[dict]):
    """
    Store document chunks and their embeddings in ChromaDB.
    """

    if not embedded_chunks:
        return 0

    ids = []
    documents = []
    embeddings = []
    metadatas = []

    for chunk in embedded_chunks:

        ids.append(
            f"{chunk['document_id']}_{chunk['chunk_index']}"
        )

        documents.append(chunk["content"])

        embeddings.append(chunk["embedding"])

        metadatas.append({
            "document_id": chunk["document_id"],
            "chunk_index": chunk["chunk_index"]
        })

    # Store vectors, text and metadata
    collection.upsert(
        ids=ids,
        documents=documents,
        embeddings=embeddings,
        metadatas=metadatas
    )

    return len(ids)


def search_similar_chunks(query_embedding: list[float], top_k: int = 5):
    """
    Find the most relevant HR policy chunks.
    """

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=top_k
    )

    return results


def search_similar_chunks(
    query_embedding: list[float],
    allowed_document_ids: list[int],
    top_k: int = 5
):
    """
    Search only documents the employee is authorized to access.
    """

    if not allowed_document_ids:
        return []

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=top_k,
        where={
            "document_id": {
                "$in": allowed_document_ids
            }
        }
    )

    return results
