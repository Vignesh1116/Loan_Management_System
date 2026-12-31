import threading
import time
from collections import defaultdict, deque

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import get_settings


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Simple sliding-window in-memory rate limiter per client IP.

    For multi-replica deployments, swap this with a Redis-backed limiter.
    """

    def __init__(self, app):
        super().__init__(app)
        self.settings = get_settings()
        self._lock = threading.Lock()
        self._requests: dict[str, deque[float]] = defaultdict(deque)
        self._auth_requests: dict[str, deque[float]] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next):
        if request.url.path in ("/health", "/api/health", "/docs", "/openapi.json"):
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        now = time.monotonic()
        window = 60.0

        is_auth = request.url.path.startswith(f"{self.settings.API_PREFIX}/auth/login")
        limit = (
            self.settings.AUTH_RATE_LIMIT_PER_MINUTE
            if is_auth
            else self.settings.RATE_LIMIT_REQUESTS_PER_MINUTE
        )
        bucket = self._auth_requests[client_ip] if is_auth else self._requests[client_ip]

        with self._lock:
            while bucket and now - bucket[0] > window:
                bucket.popleft()
            if len(bucket) >= limit:
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Too many requests. Please try again shortly."},
                    headers={"Retry-After": "60"},
                )
            bucket.append(now)

        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response
