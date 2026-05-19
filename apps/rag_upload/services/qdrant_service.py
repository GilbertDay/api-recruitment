import requests
from django.conf import settings


def create_collection():
    requests.put(
        f"{settings.QDRANT_URL}/collections/{settings.QDRANT_COLLECTION}",
        headers={
            "api-key": settings.QDRANT_API_KEY,
            "Content-Type": "application/json"
        },
        json={
            "vectors": {
                "size": 768,
                "distance": "Cosine"
            }
        }
    )


def insert_points(points):
    response = requests.put(
        f"{settings.QDRANT_URL}/collections/{settings.QDRANT_COLLECTION}/points?wait=true",
        headers={
            "api-key": settings.QDRANT_API_KEY,
            "Content-Type": "application/json"
        },
        json={
            "points": points
        }
    )

    return response