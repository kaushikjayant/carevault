"""Small in-memory sliding-window limiter (single process). Replace with Redis when running several workers."""
import threading
import time

_L = threading.Lock()
_HITS = {}


def hit(key):
    with _L:
        _HITS.setdefault(key, []).append(time.time())


def count(key, window):
    now = time.time()
    with _L:
        v = [t for t in _HITS.get(key, []) if now - t < window]
        _HITS[key] = v
        return len(v)


def clear(key):
    with _L:
        _HITS.pop(key, None)


def reset_all():
    with _L:
        _HITS.clear()
