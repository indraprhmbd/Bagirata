"""Pembatas laju sederhana, tanpa dependensi."""

import threading
import time


class Window:
    """Jendela geser per kunci, misal 60 aksi per menit per IP."""

    def __init__(self, limit, seconds):
        self.limit = limit
        self.seconds = seconds
        self.lock = threading.Lock()
        self.hits = {}

    def hit(self, key):
        now = time.monotonic()
        with self.lock:
            items = self.hits.setdefault(key, [])
            items[:] = [t for t in items if now - t < self.seconds]
            if len(items) >= self.limit:
                retry = max(1, int(self.seconds - (now - items[0])) + 1)
                return False, retry
            items.append(now)
            return True, 0

    def reset(self, key):
        with self.lock:
            self.hits.pop(key, None)


class Bucket:
    """Token bucket global, misal 600 request per detik."""

    def __init__(self, rate, capacity):
        self.rate = float(rate)
        self.capacity = float(capacity)
        self.tokens = float(capacity)
        self.stamp = time.monotonic()
        self.lock = threading.Lock()

    def take(self):
        with self.lock:
            now = time.monotonic()
            self.tokens = min(self.capacity, self.tokens + (now - self.stamp) * self.rate)
            self.stamp = now
            if self.tokens < 1.0:
                return False
            self.tokens -= 1.0
            return True
