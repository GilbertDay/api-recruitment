import logging

from django.utils import timezone

from ..models import KnowledgeBaseContent
from .embedding_service import get_embedding
from .qdrant_service import upsert_knowledge_base, delete_points_by_ids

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
    Sync one knowledge_base_contents row to Qdrant.

    1. Delete old Qdrant points if re-sync (using stored qdrant_point_ids)
    2. Chunk text
    3. Embed each chunk via nomic-embed-text
    4. Upsert to Qdrant with payload {position_id, category, text, chunk_index}
    5. Update knowledge_base_contents: sync_status, chunk_count, qdrant_point_ids, last_synced_at

    Returns dict with chunks_created and qdrant_point_ids.
    """
    kb = KnowledgeBaseContent.objects.using("recruitment").get(pk=kb_content_id)

    old_ids = kb.qdrant_point_ids or []
    if old_ids:
        try:
            delete_points_by_ids(old_ids)
        except Exception as e:
            logger.warning("Failed to delete old Qdrant points: %s", e)

    kb.sync_status = "syncing"
    kb.save(using="recruitment", update_fields=["sync_status"])

    try:
        chunks = chunk_text(content_text)
        chunks_with_embeddings = []
        for i, chunk in enumerate(chunks):
            vector = get_embedding(chunk)
            if vector:
                chunks_with_embeddings.append((chunk, vector, i))

        if not chunks_with_embeddings:
            raise ValueError("No valid embeddings generated from content_text")

        point_ids = upsert_knowledge_base(
            chunks_with_embeddings,
            position_id=position_id,
            category=category,
            knowledge_base_content_id=kb_content_id,
        )

        kb.sync_status = "synced"
        kb.chunk_count = len(point_ids)
        kb.qdrant_point_ids = point_ids
        kb.last_synced_at = timezone.now()
        kb.save(using="recruitment", update_fields=[
            "sync_status", "chunk_count", "qdrant_point_ids", "last_synced_at"
        ])

        return {
            "chunks_created": len(point_ids),
            "qdrant_point_ids": point_ids,
        }

    except Exception:
        kb.sync_status = "failed"
        kb.save(using="recruitment", update_fields=["sync_status"])
        raise
