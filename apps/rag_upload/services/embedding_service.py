import requests
from django.conf import settings


def get_embedding(text):
    response = requests.post(
        f"{settings.OLLAMA_URL}/api/embeddings",
        json={
            "model": settings.OLLAMA_EMBED_MODEL,
            "prompt": text
        }
    )

    data = response.json()

    return data.get("embedding")