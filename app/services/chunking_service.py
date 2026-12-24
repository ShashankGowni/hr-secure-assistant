
def chunk_text(
    text: str,
    chunk_size: int = 1000,
    chunk_overlap: int = 150
):
    # Validate input settings
    if chunk_size <= 0:
        raise ValueError("Chunk size must be greater than zero")

    if chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError(
            "Chunk overlap must be smaller than chunk size"
        )

    chunks = []

    start = 0
    text_length = len(text)

    while start < text_length:

        # Calculate the ending position
        end = start + chunk_size

        # Extract the current chunk
        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        if end >= text_length:
            break

        # Move forward while keeping some overlapping text
        start += chunk_size - chunk_overlap

    return chunks
