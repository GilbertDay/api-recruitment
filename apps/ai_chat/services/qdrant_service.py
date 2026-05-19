import requests
import uuid
from datetime import datetime
from django.conf import settings

HEADERS = {
    "api-key": settings.QDRANT_API_KEY,
    "Content-Type": "application/json"
}


def search_rag(vector):
    res = requests.post(
        f"{settings.QDRANT_URL}/collections/{settings.QDRANT_COLLECTION}/points/search",
        json={
            "vector": vector,
            "limit": 10,
            "score_threshold": 0.3,
            "with_payload": True
        },
        headers=HEADERS
    )

    data = res.json().get("result", [])
    return "\n".join([x["payload"].get("text", "") for x in data])


def search_cache(vector):
    res = requests.post(
        f"{settings.QDRANT_URL}/collections/{settings.QDRANT_CACHE_COLLECTION}/points/search",
        json={
            "vector": vector,
            "limit": 1,
            "score_threshold": settings.SEMANTIC_CACHE_THRESHOLD,
            "with_payload": True
        },
        headers=HEADERS
    )

    data = res.json().get("result", [])
    if not data:
        return None

    return data[0]["payload"].get("reply")


def ensure_cache_collection(vector_size):
    res = requests.get(
        f"{settings.QDRANT_URL}/collections/{settings.QDRANT_CACHE_COLLECTION}",
        headers=HEADERS
    )
    if res.status_code == 404:
        requests.put(
            f"{settings.QDRANT_URL}/collections/{settings.QDRANT_CACHE_COLLECTION}",
            json={
                "vectors": {
                    "size": vector_size,
                    "distance": "Cosine"
                }
            },
            headers=HEADERS
        )


def store_cache(message, reply, vector):
    ensure_cache_collection(len(vector))
    res = requests.put(
        f"{settings.QDRANT_URL}/collections/{settings.QDRANT_CACHE_COLLECTION}/points",
        json={
            "points": [
                {
                    "id": str(uuid.uuid4()),
                    "vector": vector,
                    "payload": {
                        "message": message,
                        "reply": reply,
                        "created_at": datetime.now().isoformat()
                    }
                }
            ]
        },
        headers=HEADERS
    )
    return res.json()   