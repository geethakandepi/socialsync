from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import datetime, timezone

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.core.config import get_settings


@dataclass
class RateLimitBucket:
    timestamps: deque[float]


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app) -> None:
        super().__init__(app)
        self._buckets = defaultdict(lambda: RateLimitBucket(timestamps=deque()))

    async def dispatch(self, request: Request, call_next):
        settings = get_settings()
        client_ip = request.client.host if request.client else "unknown"
        bucket = self._buckets[client_ip]
        now = datetime.now(timezone.utc).timestamp()
        window_start = now - settings.rate_limit_window_seconds

        while bucket.timestamps and bucket.timestamps[0] < window_start:
            bucket.timestamps.popleft()

        if len(bucket.timestamps) >= settings.rate_limit_requests:
            return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded"})

        bucket.timestamps.append(now)
        return await call_next(request)
