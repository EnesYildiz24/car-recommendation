"""Einfacher In-Process-Rate-Limiter (Sliding Window). Kein Redis nötig:
der Dockerfile startet uvicorn ohne --workers (ein einziger Prozess), also
gibt es kein Problem mit Zustand, der zwischen Prozessen auseinanderläuft —
für den Traffic eines Hobby-Projekts völlig ausreichend."""

import threading
import time
from collections import defaultdict

from fastapi import HTTPException, Request


class RateLimiter:
    def __init__(self, max_calls: int, window_seconds: float):
        self.max_calls = max_calls
        self.window_seconds = window_seconds
        self._hits: dict[str, list[float]] = defaultdict(list)
        self._lock = threading.Lock()

    def check(self, key: str) -> None:
        now = time.monotonic()
        with self._lock:
            hits = [t for t in self._hits[key] if now - t < self.window_seconds]
            if len(hits) >= self.max_calls:
                raise HTTPException(status_code=429, detail="Zu viele Anfragen — bitte kurz warten.")
            hits.append(now)
            self._hits[key] = hits

    def reset(self) -> None:
        """Nur für Tests — sonst könnten sich Tests gegenseitig ins
        Rate-Limit laufen lassen, wenn sie dieselbe Limiter-Instanz teilen."""
        with self._lock:
            self._hits.clear()


register_limiter = RateLimiter(max_calls=5, window_seconds=60)
login_ip_limiter = RateLimiter(max_calls=10, window_seconds=60)
login_email_limiter = RateLimiter(max_calls=5, window_seconds=60)
resend_verification_limiter = RateLimiter(max_calls=3, window_seconds=300)
verify_email_limiter = RateLimiter(max_calls=20, window_seconds=60)


def client_ip(request: Request) -> str:
    # request.client ist None nur in synthetischen Test-Requests ohne
    # Transport — dann ein fester Platzhalter statt eines Absturzes.
    return request.client.host if request.client else "unknown"
