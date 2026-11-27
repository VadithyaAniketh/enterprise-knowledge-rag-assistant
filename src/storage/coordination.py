"""Serialize mutations and retrieval snapshots within the single API process."""

from functools import wraps
from threading import RLock

storage_lock = RLock()


def synchronized(function):
    @wraps(function)
    def wrapped(*args, **kwargs):
        with storage_lock:
            return function(*args, **kwargs)
    return wrapped
