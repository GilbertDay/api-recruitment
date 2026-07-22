import logging

from .embedding_service import get_embedding
from .pgvector_service import upsert_knowledge_base

logger = logging.getLogger(__name__)

CHUNK_SIZE = 500


def chunk_text(text, size=CHUNK_SIZE):
    """Split text into ~size-char chunks at word boundaries."""
    chunks = []
    text = text.strip()
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            last_space = text.rfind(" ", start, end)
            if last_space > start:
                end = last_space
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        start = end
    return chunks


def sync_knowledge_base(kb_content_id, content_text, position_id, category):
    """
    Sync one knowledge_base_contents row to pgvector.

    1. Chunk text
    2. Embed each chunk via nomic-embed-text
    3. Upsert to knowledge_base_chunks (delete old + insert new, atomic)

    Returns {"chunks_created": N}.
    """
    chunks = chunk_text(content_text)
    chunks_with_embeddings = []
    for i, chunk in enumerate(chunks):
        vector = get_embedding(chunk)
        if vector:
            chunks_with_embeddings.append((chunk, vector, i))

    if not chunks_with_embeddings:
        raise ValueError("No valid embeddings generated from content_text")

    count = upsert_knowledge_base(
        chunks_with_embeddings,
        position_id=position_id,
        category=category,
        content_id=kb_content_id,
    )
    return {"chunks_created": count}
