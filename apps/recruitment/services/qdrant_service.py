import uuid
import requests
from django.conf import settings


def _headers():
    return {
        "api-key": settings.QDRANT_API_KEY,
        "Content-Type": "application/json",
    }


def _url(path):
    return f"{settings.QDRANT_URL}{path}"


def _kb_collection():
    return settings.QDRANT_KB_COLLECTION


def ensure_kb_collection(vector_size=768):
    col = _kb_collection()
    res = requests.get(_url(f"/collections/{col}"), headers=_headers(), timeout=10)
    if res.status_code == 404:
        requests.put(
            _url(f"/collections/{col}"),
            headers=_headers(),
            json={"vectors": {"size": vector_size, "distance": "Cosine"}},
            timeout=15,
        )


def upsert_knowledge_base(chunks_with_embeddings, position_id, category, knowledge_base_content_id):
    """
    Upsert knowledge base chunks to Qdrant.

    chunks_with_embeddings: list of (text, vector, chunk_index)
    Returns list of point_id strings.

    Payload schema: {text, position_id, category, knowledge_base_content_id, chunk_index}
    CV is NEVER passed here — only knowledge base documents.
    """
    ensure_kb_collection()
    points = []
    point_ids = []
    for text, vector, chunk_index in chunks_with_embeddings:
        point_id = str(uuid.uuid4())
        point_ids.append(point_id)
        points.append({
            "id": point_id,
            "vector": vector,
            "payload": {
                "text": text,
                "position_id": position_id,
                "category": category,
                "knowledge_base_content_id": knowledge_base_content_id,
                "chunk_index": chunk_index,
            },
        })

    res = requests.put(
        _url(f"/collections/{_kb_collection()}/points?wait=true"),
        headers=_headers(),
        json={"points": points},
        timeout=30,
    )
    res.raise_for_status()
    return point_ids


def delete_points_by_ids(point_ids):
    """Delete specific points by their IDs (used before re-sync)."""
    if not point_ids:
        return
    res = requests.post(
        _url(f"/collections/{_kb_collection()}/points/delete?wait=true"),
        headers=_headers(),
        json={"points": point_ids},
        timeout=15,
    )
    res.raise_for_status()


def search_knowledge_base(vector, position_id, categories=None, limit=10, score_threshold=0.3):
    """
    Semantic search with mandatory position_id filter.
    Optional additional filter on category.
    """
    must = [{"key": "position_id", "match": {"value": position_id}}]
    if categories:
        must.append({"key": "category", "match": {"any": categories}})

    res = requests.post(
        _url(f"/collections/{_kb_collection()}/points/search"),
        headers=_headers(),
        json={
            "vector": vector,
            "limit": limit,
            "score_threshold": score_threshold,
            "filter": {"must": must},
            "with_payload": True,
        },
        timeout=15,
    )
    res.raise_for_status()
    return res.json().get("result", [])


def search_alternative_positions(vector, limit=50, score_threshold=0.2):
    """
    Search across ALL positions (no position_id filter).
    Only category IN ["job_description", "competency"] — excludes requirement & evaluation_criteria.
    Used exclusively for alternative position recommendation (ephemeral vector, never stored).
    """
    must = [{"key": "category", "match": {"any": ["job_description", "competency"]}}]
    res = requests.post(
        _url(f"/collections/{_kb_collection()}/points/search"),
        headers=_headers(),
        json={
            "vector": vector,
            "limit": limit,
            "score_threshold": score_threshold,
            "filter": {"must": must},
            "with_payload": True,
        },
        timeout=15,
    )
    res.raise_for_status()
    return res.json().get("result", [])
