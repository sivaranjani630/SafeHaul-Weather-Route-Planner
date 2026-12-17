"""Tiny thread-safe TTL cache so repeated plans (and the departure advisor) never re-hit third-party APIs."""
import threading
import time


class TTLCache:
    def __init__(self, ttl_seconds=1800, max_items=2000):
        self.ttl = ttl_seconds
        self.max_items = max_items
        self._data = {}
        self._lock = threading.Lock()

    def get(self, key):
        with self._lock:
            hit = self._data.get(key)
            if not hit:
                return None
            expires, value = hit
            if expires < time.time():
                self._data.pop(key, None)
                return None
            return value

    def set(self, key, value, ttl=None):
        with self._lock:
            if len(self._data) >= self.max_items:
                oldest = min(self._data, key=lambda k: self._data[k][0])
                self._data.pop(oldest, None)
            self._data[key] = (time.time() + (ttl or self.ttl), value)
