import requests
from django.conf import settings


def get_embedding(text: str):
    res = requests.post(
        f"{settings.OLLAMA_URL}/api/embeddings",
        json={
            "model": settings.OLLAMA_EMBED_MODEL,
            "prompt": text
        }
    )
    return res.json().get("embedding", [])