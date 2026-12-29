"""A tiny keep-it-for-a-few-seconds cache for the pages that read the Databricks Volume (each read takes about 2 to 4 s).
`cached(key, seconds, fn)` returns the last answer if it is younger than `seconds`; `clear(prefix)` forgets it after a write."""
from __future__ import annotations

import threading
import time

_lock = threading.Lock()
_store: dict[str, tuple[float, object]] = {}


def cached(key: str, seconds: float, fn):
    now = time.time()
    with _lock:
        hit = _store.get(key)
    if hit and now - hit[0] < seconds:
        return hit[1]
    value = fn()                       # read outside the lock, so one slow read never blocks the other pages
    with _lock:
        _store[key] = (time.time(), value)
    return value


def clear(prefix: str = "") -> None:
    with _lock:
        for k in [k for k in _store if k.startswith(prefix)]:
            del _store[k]


def put(key: str, value) -> None:
    with _lock:
        _store[key] = (time.time(), value)
