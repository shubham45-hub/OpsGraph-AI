from threading import RLock

from cachetools import TTLCache

from observability.metrics import (
    CACHE_REQUESTS
)


rag_cache = TTLCache(
    maxsize=128,
    ttl=300
)

cache_lock = RLock()


def get_cached_result(key):

    with cache_lock:

        if key in rag_cache:

            CACHE_REQUESTS.labels(
                "rag",
                "hit"
            ).inc()

            return rag_cache[key]

        CACHE_REQUESTS.labels(
            "rag",
            "miss"
        ).inc()

        return None


def set_cached_result(key, value):

    with cache_lock:

        rag_cache[key] = value


def clear_rag_cache():

    with cache_lock:

        rag_cache.clear()