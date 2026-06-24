import requests
from django.conf import settings


def get_embedding(text):
    """Embed text via nomic-embed-text through Ollama. Returns vector list or []."""
    res = requests.post(
        f"{settings.OLLAMA_URL}/api/embeddings",
        json={"model": settings.OLLAMA_EMBED_MODEL, "prompt": text},
        timeout=30,
    )
    res.raise_for_status()
    return res.json().get("embedding", [])
