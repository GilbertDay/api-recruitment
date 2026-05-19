from django.core.cache import cache
import hashlib

def cache_key(message: str):
    return "chat:" + hashlib.md5(message.lower().strip().encode()).hexdigest()


def get_exact(message):
    return cache.get(cache_key(message))


def set_exact(message, value, ttl=3600):
    cache.set(cache_key(message), value, ttl)